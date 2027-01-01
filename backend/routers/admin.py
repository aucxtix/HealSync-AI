"""Admin command centre: stats, user CRUD, global audit logs, AI task monitoring, healing, and reminders."""

from __future__ import annotations

import csv
import io
import os
import sqlite3
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from mediconnect.healing import run_healing_cycle
from mediconnect.llm import LocalLLMClient
from mediconnect.notifications import send_due_reminders
from mediconnect.rules import get_impact_metrics

from ..auth import audit_actor, get_db, require_roles
from ..config import get_integration_status
from ..schema import hash_password

router = APIRouter(prefix="/api/admin", tags=["Admin Control Centre"])


class AdminUserCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=160)
    role: str
    password: str = Field(min_length=8, max_length=128)
    linked_entity_id: str = ""
    phone: str = ""


class AdminUserUpdateRequest(BaseModel):
    name: str | None = None
    role: str | None = None
    status: str | None = None
    phone: str | None = None
    linked_entity_id: str | None = None


@router.get("/overview")
def admin_overview(
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    return {
        "counts": {
            "patients": conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0],
            "doctors": conn.execute("SELECT COUNT(*) FROM doctors").fetchone()[0],
            "pharmacies": conn.execute("SELECT COUNT(DISTINCT pharmacy_id) FROM stock").fetchone()[0],
            "technicians": conn.execute("SELECT COUNT(*) FROM technicians").fetchone()[0],
            "appointments": conn.execute("SELECT COUNT(*) FROM tasks WHERE type = 'booking'").fetchone()[0],
            "active_prescriptions": conn.execute("SELECT COUNT(*) FROM tasks WHERE type = 'prescription' AND status = 'active'").fetchone()[0],
            "pending_orders": conn.execute("SELECT COUNT(*) FROM tasks WHERE type = 'pharmacy_order' AND status IN ('proposed', 'awaiting_approval')").fetchone()[0],
            "failed_workflows": conn.execute("SELECT COUNT(*) FROM tasks WHERE status IN ('failed', 'escalated')").fetchone()[0],
            "emergency_requests": conn.execute("SELECT COUNT(*) FROM ambulance_requests").fetchone()[0],
            "emails_sent": conn.execute("SELECT COUNT(*) FROM email_outbox").fetchone()[0],
        },
        "impact": get_impact_metrics(conn),
        "integrations": get_integration_status(),
    }


@router.get("/users")
def list_users(
    role: str = Query(default=""),
    search: str = Query(default=""),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    conditions = ["1=1"]
    params: list[Any] = []
    if role.strip():
        conditions.append("role = ?")
        params.append(role.strip())
    if search.strip():
        conditions.append("(lower(name) LIKE lower(?) OR lower(email) LIKE lower(?) OR lower(user_id) LIKE lower(?))")
        s = f"%{search.strip()}%"
        params.extend([s, s, s])
    where = " AND ".join(conditions)
    total = conn.execute(f"SELECT COUNT(*) FROM users WHERE {where}", params).fetchone()[0]
    rows = conn.execute(
        f"SELECT user_id, email, name, role, linked_entity_id, status, phone, created_at, updated_at "
        f"FROM users WHERE {where} ORDER BY id DESC LIMIT ? OFFSET ?",
        [*params, limit, offset],
    ).fetchall()
    return {"total": total, "items": [dict(r) for r in rows]}


@router.post("/users", status_code=201)
def create_user(
    body: AdminUserCreateRequest,
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    if body.role not in {"patient", "doctor", "pharmacist", "lab_tech", "admin"}:
        raise HTTPException(status_code=400, detail="Invalid role.")
    email = body.email.strip().lower()
    if conn.execute("SELECT 1 FROM users WHERE lower(email) = ?", (email,)).fetchone():
        raise HTTPException(status_code=409, detail="Email already registered.")
    uid = f"USR_{uuid.uuid4().hex[:6].upper()}"
    conn.execute(
        "INSERT INTO users (user_id, email, name, role, password_hash, linked_entity_id, status, phone) "
        "VALUES (?, ?, ?, ?, ?, ?, 'active', ?)",
        (uid, email, body.name.strip(), body.role, hash_password(body.password), body.linked_entity_id.strip(), body.phone.strip()),
    )
    audit_actor(conn, user, "admin_user_created", uid, f"role={body.role} email={email}")
    conn.commit()
    return dict(
        conn.execute(
            "SELECT user_id, email, name, role, linked_entity_id, status, phone, created_at FROM users WHERE user_id = ?",
            (uid,),
        ).fetchone()
    )


@router.patch("/users/{target_user_id}")
def update_user(
    target_user_id: str,
    body: AdminUserUpdateRequest,
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    target = conn.execute("SELECT * FROM users WHERE user_id = ?", (target_user_id,)).fetchone()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")

    # Protect last active super-admin
    if target["role"] == "admin" and (
        (body.status == "suspended") or (body.role and body.role != "admin")
    ):
        active_admins = conn.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'admin' AND status = 'active'"
        ).fetchone()[0]
        if active_admins <= 1:
            raise HTTPException(status_code=400, detail="Cannot suspend or demote the last active super-admin.")

    updates, params = [], []
    for col, val in [
        ("name", body.name),
        ("role", body.role),
        ("status", body.status),
        ("phone", body.phone),
        ("linked_entity_id", body.linked_entity_id),
    ]:
        if val is not None:
            updates.append(f"{col} = ?")
            params.append(val.strip())
    if updates:
        updates.append("updated_at = datetime('now')")
        params.append(target_user_id)
        conn.execute(f"UPDATE users SET {', '.join(updates)} WHERE user_id = ?", params)
    audit_actor(conn, user, "admin_user_updated", target_user_id, f"status={body.status} role={body.role}")
    conn.commit()
    return dict(
        conn.execute(
            "SELECT user_id, email, name, role, linked_entity_id, status, phone, updated_at FROM users WHERE user_id = ?",
            (target_user_id,),
        ).fetchone()
    )


@router.delete("/users/{target_user_id}")
def delete_user(
    target_user_id: str,
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    target = conn.execute("SELECT * FROM users WHERE user_id = ?", (target_user_id,)).fetchone()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    if target["role"] == "admin":
        active_admins = conn.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'admin' AND status = 'active'"
        ).fetchone()[0]
        if active_admins <= 1:
            raise HTTPException(status_code=400, detail="Cannot delete the last active super-admin.")
    conn.execute("UPDATE users SET status = 'suspended', updated_at = datetime('now') WHERE user_id = ?", (target_user_id,))
    audit_actor(conn, user, "admin_user_suspended", target_user_id, "Soft-deleted / suspended")
    conn.commit()
    return {"suspended": True, "user_id": target_user_id}


@router.get("/audit")
def list_audit(
    actor: str = Query(default=""),
    action: str = Query(default=""),
    search: str = Query(default=""),
    limit: int = Query(default=100, ge=1, le=500),
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    conditions = ["1=1"]
    params: list[Any] = []
    if actor.strip():
        conditions.append("lower(actor) LIKE lower(?)")
        params.append(f"%{actor.strip()}%")
    if action.strip():
        conditions.append("lower(action) LIKE lower(?)")
        params.append(f"%{action.strip()}%")
    if search.strip():
        conditions.append("(lower(details) LIKE lower(?) OR lower(entity) LIKE lower(?))")
        params.extend([f"%{search.strip()}%", f"%{search.strip()}%"])
    where = " AND ".join(conditions)
    rows = conn.execute(
        f"SELECT * FROM audit_log WHERE {where} ORDER BY id DESC LIMIT ?", [*params, limit]
    ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.get("/audit/export")
def export_audit_csv(
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    rows = conn.execute("SELECT id, created_at, actor, action, entity, details FROM audit_log ORDER BY id DESC LIMIT 1000").fetchall()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "created_at", "actor", "action", "entity", "details"])
    for r in rows:
        writer.writerow([r["id"], r["created_at"], r["actor"], r["action"], r["entity"], r["details"]])
    buf.seek(0)
    audit_actor(conn, user, "audit_exported", "audit_log", f"rows={len(rows)}")
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=healsync_audit_log.csv"},
    )


@router.get("/tasks")
def list_tasks(
    status_filter: str = Query(default="", alias="status"),
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    if status_filter.strip():
        rows = conn.execute("SELECT * FROM tasks WHERE status = ? ORDER BY id DESC LIMIT 150", (status_filter.strip(),)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM tasks ORDER BY id DESC LIMIT 150").fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/tasks/{task_id}/retry")
def retry_task(
    task_id: str,
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    task = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    conn.execute("UPDATE tasks SET status = 'failed', attempts = 0 WHERE id = ?", (task["id"],))
    audit_actor(conn, user, "task_retry_queued", task_id, "Admin queued task for self-healing retry")
    conn.commit()
    return {"task_id": task_id, "status": "failed"}


@router.post("/heal")
def trigger_heal(
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    llm = LocalLLMClient()
    res = run_healing_cycle(conn, llm, approval_callback=lambda *_: False)
    audit_actor(conn, user, "admin_heal_triggered", res["task_id"] if res else "none", str(res))
    return {"result": res or {"message": "No open failures to heal."}}


@router.post("/reminders/send-due")
def trigger_reminders(
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    sent = send_due_reminders(conn)
    audit_actor(conn, user, "admin_reminders_sent", "reminder_service", f"count={len(sent)}")
    return {"sent_count": len(sent), "items": sent}


@router.get("/notifications")
def list_notifications(
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    rows = conn.execute("SELECT * FROM email_outbox ORDER BY id DESC LIMIT 100").fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/run-agent")
def run_agent_workflow_check(
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    """Run a safe live verification across the emergency gate, reminders, healing, and Master Agent."""
    from mediconnect.agents import build_medi_connect_agent
    from mediconnect.rules import check_emergency, validate_proposals

    steps: list[dict[str, Any]] = []

    # 1. Deterministic emergency gate check (non-destructive)
    em_resp = check_emergency(conn, "admin_agent_check", "routine checkup inquiry")
    steps.append({"step": "Emergency Triage Gate", "status": "ok" if em_resp is None else "failed", "detail": "Non-emergency passed through; regex gate active."})

    # 2. Due reminders dispatcher
    sent = send_due_reminders(conn)
    steps.append({"step": "Email Reminder Dispatcher", "status": "ok", "detail": f"Dispatched {len(sent)} due reminder(s)."})

    # 3. Self-healing cycle
    llm = LocalLLMClient()
    try:
        heal_res = run_healing_cycle(conn, llm, approval_callback=lambda *_: False)
        steps.append({"step": "Self-Healing Agent", "status": "ok", "detail": str(heal_res or "No open failures to heal.")})
    except Exception as exc:
        steps.append({"step": "Self-Healing Agent", "status": "failed", "detail": str(exc)})

    # 4. Master Agent + Rules Engine check
    try:
        master = build_medi_connect_agent(conn, llm)
        reply = master.run(
            "Session ID: admin_smoke\n"
            "Do not call any tools or propose any bookings or orders for this readiness ping.\n"
            "Patient message: Briefly confirm in one sentence that you are online and ready to coordinate care for HealSync AI."
        )
        outcomes = validate_proposals(conn, "admin_smoke")
        steps.append({"step": "Master Agent (LLM)", "status": "ok", "detail": f"{reply[:160]} (proposals={len(outcomes)})"})
    except Exception as exc:
        steps.append({"step": "Master Agent (LLM)", "status": "fallback", "detail": f"LLM unavailable: {exc}"})

    audit_actor(conn, user, "admin_agent_run", "master_agent", f"steps={len(steps)}")
    overall = "ok" if all(s["status"] in {"ok", "fallback"} for s in steps) else "failed"
    return {"overall": overall, "steps": steps}


class LLMModeRequest(BaseModel):
    mode: str = Field(pattern="^(online|local)$")
    model: str = ""


def _save_online_defaults(conn: sqlite3.Connection) -> None:
    import os
    conn.execute(
        "CREATE TABLE IF NOT EXISTS platform_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
    )
    if not conn.execute("SELECT 1 FROM platform_settings WHERE key='online_base_url'").fetchone():
        cur_url = os.environ.get("LOCAL_LLM_BASE_URL", "")
        if "11434" not in cur_url and cur_url:
            conn.execute("INSERT OR REPLACE INTO platform_settings (key, value) VALUES ('online_base_url', ?)", (cur_url,))
            conn.execute("INSERT OR REPLACE INTO platform_settings (key, value) VALUES ('online_model', ?)", (os.environ.get("LOCAL_LLM_MODEL", "gemini-2.5-flash"),))
            conn.execute("INSERT OR REPLACE INTO platform_settings (key, value) VALUES ('online_api_key', ?)", (os.environ.get("LOCAL_LLM_API_KEY", ""),))
    conn.commit()


def _find_ollama_bin() -> str:
    import shutil
    from pathlib import Path

    found = shutil.which("ollama")
    if found:
        return found
    for cand in (
        Path.home() / ".local" / "bin" / "ollama",
        Path("/usr/local/bin/ollama"),
        Path("/usr/bin/ollama"),
    ):
        if cand.is_file() and os.access(cand, os.X_OK):
            return str(cand)
    return ""


def _probe_ollama() -> tuple[bool, bool, list[str]]:
    import json, urllib.request

    installed = bool(_find_ollama_bin())
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=1.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            models = [m.get("name", "") for m in data.get("models", []) if m.get("name")]
            return True if models or installed else False, True, models
    except Exception:
        return installed, False, []


def _ensure_ollama_running() -> tuple[bool, list[str]]:
    import subprocess, time

    installed, running, models = _probe_ollama()
    if running:
        return True, models
    ollama_bin = _find_ollama_bin()
    if not ollama_bin:
        return False, []
    env = os.environ.copy()
    env.setdefault("OLLAMA_FLASH_ATTENTION", "1")
    env.setdefault("OLLAMA_KEEP_ALIVE", "30m")
    subprocess.Popen(
        [ollama_bin, "serve"],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    for _ in range(16):
        time.sleep(0.5)
        _, running, models = _probe_ollama()
        if running:
            return True, models
    return False, []


def _warm_ollama_model(model: str) -> None:
    import json, urllib.request

    try:
        req = urllib.request.Request(
            "http://127.0.0.1:11434/api/generate",
            data=json.dumps({"model": model, "keep_alive": "30m"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=25):
            pass
    except Exception:
        pass


@router.get("/llm-mode")
def get_llm_mode(
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    _save_online_defaults(conn)
    base_url = os.environ.get("LOCAL_LLM_BASE_URL", "http://127.0.0.1:11434/v1")
    model = os.environ.get("LOCAL_LLM_MODEL", "qwen2.5:7b")
    mode = "local" if ("11434" in base_url or "localhost" in base_url or "127.0.0.1" in base_url) else "online"
    ollama_installed, ollama_running, ollama_models = _probe_ollama()
    has_online_key = bool(
        (conn.execute("SELECT value FROM platform_settings WHERE key='online_api_key'").fetchone() or [""])[0]
        or (mode == "online" and os.environ.get("LOCAL_LLM_API_KEY", "") not in ("", "ollama"))
    )
    return {
        "mode": mode,
        "base_url": base_url,
        "model": model,
        "has_online_key": has_online_key,
        "ollama_installed": ollama_installed,
        "ollama_running": ollama_running,
        "ollama_models": ollama_models,
        "install_command": "~/.local/bin/ollama pull qwen2.5:7b" if ollama_installed else "curl -fsSL https://ollama.com/install.sh | sh && ollama pull qwen2.5:7b",
    }


@router.post("/llm-mode")
def set_llm_mode(
    body: LLMModeRequest,
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    _save_online_defaults(conn)
    if body.mode == "local":
        ollama_bin = _find_ollama_bin()
        ollama_running, ollama_models = _ensure_ollama_running()
        if not ollama_bin and not ollama_running:
            raise HTTPException(
                status_code=400,
                detail="Ollama binary not found on this machine. Install Ollama first.",
            )
        if not ollama_running:
            raise HTTPException(
                status_code=503,
                detail="Ollama is installed but failed to start on 127.0.0.1:11434.",
            )
        preferred = ["qwen2.5:3b", "qwen2.5:7b", "llama3.2:3b", "llama3.1:8b"]
        requested = body.model.strip()
        if requested:
            if ollama_models and requested not in ollama_models:
                raise HTTPException(
                    status_code=400,
                    detail=f"Model '{requested}' is not pulled yet. Installed: {', '.join(ollama_models)}",
                )
            chosen_model = requested
        else:
            chosen_model = next((m for m in preferred if m in ollama_models), ollama_models[0] if ollama_models else "")
        if not chosen_model:
            raise HTTPException(
                status_code=400,
                detail="Ollama is running but no local model is pulled yet. Run: ollama pull qwen2.5:7b",
            )

        _warm_ollama_model(chosen_model)
        os.environ["LOCAL_LLM_BASE_URL"] = "http://127.0.0.1:11434/v1"
        os.environ["LOCAL_LLM_MODEL"] = chosen_model
        os.environ["LOCAL_LLM_API_KEY"] = "ollama"
        conn.execute("INSERT OR REPLACE INTO platform_settings (key, value) VALUES ('active_llm_mode', 'local')")
        audit_actor(conn, user, "llm_mode_changed", "llm_engine", f"mode=local model={chosen_model}")
        conn.commit()
        return {
            "mode": "local",
            "model": chosen_model,
            "base_url": os.environ["LOCAL_LLM_BASE_URL"],
            "ollama_installed": True,
            "ollama_running": True,
            "ollama_models": ollama_models,
            "warning": "",
        }

    row_url = conn.execute("SELECT value FROM platform_settings WHERE key='online_base_url'").fetchone()
    row_mod = conn.execute("SELECT value FROM platform_settings WHERE key='online_model'").fetchone()
    row_key = conn.execute("SELECT value FROM platform_settings WHERE key='online_api_key'").fetchone()
    if not row_key or not row_key[0]:
        raise HTTPException(status_code=400, detail="No online API key saved in .env. Set LOCAL_LLM_API_KEY in .env first.")
    os.environ["LOCAL_LLM_BASE_URL"] = row_url[0] if row_url else "https://generativelanguage.googleapis.com/v1beta/openai"
    os.environ["LOCAL_LLM_MODEL"] = body.model.strip() or (row_mod[0] if row_mod else "gemini-2.5-flash")
    os.environ["LOCAL_LLM_API_KEY"] = row_key[0]
    conn.execute("INSERT OR REPLACE INTO platform_settings (key, value) VALUES ('active_llm_mode', 'online')")
    audit_actor(conn, user, "llm_mode_changed", "llm_engine", f"mode=online model={os.environ['LOCAL_LLM_MODEL']}")
    conn.commit()
    return {
        "mode": "online",
        "model": os.environ["LOCAL_LLM_MODEL"],
        "base_url": os.environ["LOCAL_LLM_BASE_URL"],
        "warning": "",
    }
