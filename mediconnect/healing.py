"""Self-healing background loop and demo failure injector for MediConnect AI."""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
import time
from typing import Any, Callable

from .db import log_audit
from .llm import LocalLLMClient

DEFAULT_SUBSTITUTES = {"DemoMed 100mg": "DemoMed-Sub 100mg"}
DEFAULT_ADMIN_EMAIL = "mediconnect.system.agent@gmail.com"

FIX_AGENT_SYSTEM_PROMPT = (
    "Pick exactly one action from the allowed list and explain why in one sentence. "
    "Prefer reorder_other_pharmacy over substitute_medicine. Use alert_admin only if nothing else fits. "
    "Never give medical advice. Return ONLY valid JSON: "
    '{"action": "<one allowed action>", "reason": "<one sentence>"}'
)


def _is_overdue(deadline: str) -> bool:
    if not deadline:
        return False
    try:
        parsed = dt.datetime.fromisoformat(deadline.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed < dt.datetime.now(dt.timezone.utc)
    except ValueError:
        return False


def infer_failure(task: sqlite3.Row) -> str:
    if task["failure_type"]:
        return str(task["failure_type"])
    t_type, status, deadline = task["type"], task["status"], task["deadline"]
    if t_type == "reminder" and status == "scheduled" and _is_overdue(deadline):
        return "missed_followup"
    if t_type == "report_pending" and status == "waiting" and _is_overdue(deadline):
        return "delayed_report"
    if t_type == "report_share" and status == "sent" and _is_overdue(deadline):
        return "unopened_report"
    if status == "failed" and t_type == "pharmacy_order":
        return "out_of_stock"
    if status == "failed" and t_type == "sample_collection":
        return "lab_cancelled"
    return ""


def _parse_json(raw: str | None) -> dict[str, Any]:
    try:
        data = json.loads(raw or "{}")
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def guard_decision(candidate: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    """Ensure the AI's chosen fix is in `allowed`, falling back to `alert_admin`."""
    raw_action = candidate.get("action", "")
    ok = raw_action in ctx["allowed"]
    action = raw_action if ok else "alert_admin"
    reason = (
        str(candidate.get("reason") or "")
        if ok
        else "The AI gave no allowed action, so an admin must review it."
    )
    approver_map = {
        "substitute_medicine": ctx["doctor_email"],
        "remind_doctor_report": ctx["doctor_email"],
        "chase_lab": ctx["admin_email"],
    }
    approver = approver_map.get(action) or ctx["patient_email"]
    ask_map = {
        "reorder_other_pharmacy": (
            f"Approve moving your order for {ctx['item']} to pharmacy {ctx['other_pharmacy']}?"
        ),
        "substitute_medicine": (
            f"Patient {ctx['patient_id']}: {ctx['item']} is out of stock. "
            f"Approve the substitute {ctx['sub_name']}?"
        ),
        "reschedule_collection": (
            "Your lab collection was cancelled. Approve a new collection tomorrow, 9 to 11 am?"
        ),
        "chase_lab": (
            f"A report is delayed ({ctx['summary']}). Chase the lab, then approve once arrived."
        ),
        "remind_doctor_report": (
            f"A report is unopened ({ctx['summary']}). Please open it, then approve to confirm."
        ),
        "send_new_reminder": (
            f"You missed a follow-up: {ctx['summary']}. Approve once completed or rebooked."
        ),
    }
    return {
        **ctx,
        "action": action,
        "reason": reason,
        "approver": approver,
        "ask": ask_map.get(action, ""),
    }


def _choose_fix(llm: LocalLLMClient, ctx: dict[str, Any]) -> dict[str, Any]:
    prompt = (
        f"Failure: {ctx['failure']}\n"
        f"Task: {ctx['summary']}\n"
        f"Previous failed attempts: {ctx['attempts']}\n"
        f"Allowed actions: {', '.join(ctx['allowed'])}"
    )
    try:
        resp = llm.chat(
            [
                {"role": "system", "content": FIX_AGENT_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ]
        )
        content = (resp["choices"][0]["message"].get("content") or "").strip()
        # Strip optional markdown code fences
        if content.startswith("```"):
            content = content.strip("`").lstrip("json").strip()
        return json.loads(content)
    except Exception:
        return {}


def run_healing_cycle(
    conn: sqlite3.Connection,
    llm: LocalLLMClient,
    approval_callback: Callable[[str, str, str], bool] | None = None,
    substitutes: dict[str, str] | None = None,
    admin_email: str = DEFAULT_ADMIN_EMAIL,
) -> dict[str, Any] | None:
    """Pick one failed/overdue task, propose a guarded fix, optionally approve, and update state.

    `approval_callback(approver, subject, message) -> bool` simulates email approval locally.
    If omitted, defaults to False (no reply), triggering retry/escalation logic.
    """
    subs = substitutes or DEFAULT_SUBSTITUTES
    open_statuses = ("failed", "scheduled", "waiting", "sent")
    rows = conn.execute(
        "SELECT * FROM tasks WHERE status IN ('failed', 'scheduled', 'waiting', 'sent') ORDER BY id"
    ).fetchall()

    task = None
    failure = ""
    for r in rows:
        if r["status"] in open_statuses:
            f = infer_failure(r)
            if f:
                task = r
                failure = f
                break

    if not task:
        return None

    p = _parse_json(task["payload"])
    patient = conn.execute(
        "SELECT * FROM patients WHERE patient_id = ?", (task["patient_id"],)
    ).fetchone()
    doctor = (
        conn.execute(
            "SELECT * FROM doctors WHERE doctor_id = ?", (patient["treating_doctor_id"],)
        ).fetchone()
        if patient
        else None
    )

    qty = int(p.get("quantity") or 1)
    item = str(p.get("item") or "")
    other = (
        conn.execute(
            "SELECT * FROM stock WHERE medicine = ? AND quantity >= ? LIMIT 1",
            (item, qty),
        ).fetchone()
        if item
        else None
    )
    sub_name = subs.get(item, "")
    sub = (
        conn.execute(
            "SELECT * FROM stock WHERE medicine = ? AND quantity >= ? LIMIT 1",
            (sub_name, qty),
        ).fetchone()
        if sub_name
        else None
    )

    patient_email = patient["email"] if patient else ""
    doctor_email = doctor["email"] if doctor else ""

    allowed: list[str] = []
    if failure == "out_of_stock":
        if other and patient_email:
            allowed.append("reorder_other_pharmacy")
        if sub and patient_email and doctor_email:
            allowed.append("substitute_medicine")
    if failure == "lab_cancelled" and patient_email:
        allowed.append("reschedule_collection")
    if failure == "delayed_report":
        allowed.append("chase_lab")
    if failure == "unopened_report" and doctor_email:
        allowed.append("remind_doctor_report")
    if failure == "missed_followup" and patient_email:
        allowed.append("send_new_reminder")
    allowed.append("alert_admin")

    ctx = {
        "id": task["id"],
        "task_id": task["task_id"],
        "patient_id": task["patient_id"],
        "summary": task["summary"],
        "attempts": int(task["attempts"] or 0),
        "failure": failure,
        "allowed": allowed,
        "qty": qty,
        "item": item,
        "sub_name": sub_name,
        "other_row": other["id"] if other else 0,
        "other_pharmacy": other["pharmacy_id"] if other else "",
        "sub_row": sub["id"] if sub else 0,
        "patient_email": patient_email,
        "doctor_email": doctor_email,
        "admin_email": admin_email,
    }

    # Claim task & log detection
    conn.execute(
        "UPDATE tasks SET status = 'healing', failure_type = ? WHERE id = ?",
        (failure, task["id"]),
    )
    log_audit(
        conn,
        "self_healing",
        "detected",
        task["task_id"],
        f"{failure}, attempt {ctx['attempts'] + 1}",
    )

    raw_choice = _choose_fix(llm, ctx)
    decision = guard_decision(raw_choice, ctx)
    log_audit(
        conn,
        "ai_agent",
        f"decided: {decision['action']}",
        task["task_id"],
        decision["reason"],
    )

    why = "no reply"
    if decision["action"] == "alert_admin":
        why = f"needs admin: {decision['reason']}"
    else:
        approved = (
            approval_callback(
                decision["approver"],
                "MediConnect: your approval is needed",
                f"{decision['ask']}\nWhy: {decision['reason']}",
            )
            if approval_callback
            else False
        )
        if not approved:
            why = "declined or no reply"
        else:
            if decision["action"] == "substitute_medicine":
                patient_ok = (
                    approval_callback(
                        decision["patient_email"],
                        "MediConnect: approve your order change",
                        f"Your doctor approved {decision['sub_name']} in place of {decision['item']}. Approve?",
                    )
                    if approval_callback
                    else False
                )
                if not patient_ok:
                    why = "patient declined substitute"
                    approved = False

        if approved:
            if decision["action"] in {"reorder_other_pharmacy", "substitute_medicine"}:
                row_id = (
                    decision["sub_row"]
                    if decision["action"] == "substitute_medicine"
                    else decision["other_row"]
                )
                stock_row = conn.execute("SELECT * FROM stock WHERE id = ?", (row_id,)).fetchone()
                if not stock_row or int(stock_row["quantity"]) < qty:
                    why = "stock no longer available"
                    approved = False
                else:
                    conn.execute(
                        "UPDATE stock SET quantity = quantity - ? WHERE id = ?",
                        (qty, row_id),
                    )
            if approved:
                conn.execute("UPDATE tasks SET status = 'done' WHERE id = ?", (task["id"],))
                log_audit(
                    conn,
                    "self_healing",
                    "result: done",
                    task["task_id"],
                    f"{decision['action']} confirmed",
                )
                conn.commit()
                return {"task_id": task["task_id"], "status": "done", "action": decision["action"]}

    attempts = ctx["attempts"] + 1
    escalate = decision["action"] == "alert_admin" or why == "no reply" or attempts >= 2
    new_status = "escalated" if escalate else "failed"
    conn.execute(
        "UPDATE tasks SET status = ?, attempts = ? WHERE id = ?",
        (new_status, attempts, task["id"]),
    )
    log_audit(
        conn,
        "self_healing",
        f"result: {new_status}",
        task["task_id"],
        f"{why}, attempts {attempts}",
    )
    if escalate:
        log_audit(
            conn,
            "self_healing",
            "alert_admin",
            task["task_id"],
            f"Admin notified ({admin_email}): {failure} - {why}",
        )
    conn.commit()
    return {
        "task_id": task["task_id"],
        "status": new_status,
        "action": decision["action"],
        "reason": why,
    }


def break_something(
    conn: sqlite3.Connection,
    failure: str = "out_of_stock",
    patient_id: str = "P001",
    medicine: str = "Amoxicillin 250mg",
) -> str:
    """Inject a demo failure task matching the n8n `break-something` webhook."""
    kinds = {
        "out_of_stock": "pharmacy_order",
        "lab_cancelled": "sample_collection",
        "delayed_report": "report_pending",
        "unopened_report": "report_share",
        "missed_followup": "reminder",
    }
    if failure not in kinds:
        raise ValueError(f"Unknown failure type '{failure}'. Choose from: {', '.join(kinds)}")

    task_id = f"DEMO{int(time.time() * 1000)}"
    status = "scheduled" if failure == "missed_followup" else "failed"
    summary = f"Demo {failure.replace('_', ' ')}" + (
        f": {medicine}" if failure == "out_of_stock" else ""
    )
    payload = json.dumps({"item": medicine, "quantity": 1} if failure == "out_of_stock" else {})
    deadline = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=1)).isoformat(
        timespec="seconds"
    )

    conn.execute(
        "INSERT INTO tasks (task_id, patient_id, type, status, failure_type, summary, payload, deadline, attempts) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)",
        (task_id, patient_id, kinds[failure], status, failure, summary, payload, deadline),
    )
    log_audit(conn, "demo_webhook", "failure_injected", task_id, failure)
    conn.commit()
    return task_id
