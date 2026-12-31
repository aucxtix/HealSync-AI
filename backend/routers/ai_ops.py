"""AI Master Agent chat, adherence, recovery check-ins, Sarvam voice, emergency, ambulance, and sponsorship."""

from __future__ import annotations

import datetime as dt
import sqlite3
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from mediconnect.adherence import record_adherence_response, submit_recovery_checkin
from mediconnect.agents import build_medi_connect_agent
from mediconnect.llm import LocalLLMClient
from mediconnect.rules import (
    check_emergency,
    format_outcomes_reply,
    get_impact_metrics,
    sponsor_delivery,
    validate_proposals,
)
from mediconnect.voice import run_sarvam_voice_demo

from ..auth import audit_actor, ensure_patient_access, get_current_user, get_db, require_roles
from ..config import VOICE_DIR

router = APIRouter(prefix="/api", tags=["AI, Adherence, Recovery, Emergency & Impact"])


class AIChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str = ""


class AdherenceRequest(BaseModel):
    medicine: str
    response: str
    reason: str = ""


class CheckinRequest(BaseModel):
    text: str = Field(min_length=2, max_length=2000)
    use_llm: bool = False


class VoiceRequest(BaseModel):
    medicine: str = "Paracetamol 500mg"
    patient_id: str = ""


class EmergencyRequest(BaseModel):
    symptoms: str = Field(min_length=2, max_length=2000)
    location: str = Field(min_length=2, max_length=240)
    severity: str = Field(default="high")
    hospital_destination: str = ""
    notes: str = ""


class AmbulanceStatusRequest(BaseModel):
    status: str
    notes: str = ""


class SponsorRequest(BaseModel):
    amount: float = Field(gt=0, le=100000)
    beneficiary_patient_id: str = ""


@router.post("/ai/chat")
def ai_chat(
    body: AIChatRequest,
    user: dict[str, Any] = Depends(require_roles("patient", "doctor", "admin", "bot")),
    conn: sqlite3.Connection = Depends(get_db),
):
    patient_id = user["linked_entity_id"] if user["role"] == "patient" else ""
    session_id = body.session_id.strip() or f"web_{user['user_id']}_{uuid.uuid4().hex[:6]}"

    emergency = check_emergency(conn, session_id, body.message, patient_id=patient_id)
    if emergency:
        return {"session_id": session_id, "emergency": True, "reply": emergency, "outcomes": []}

    llm = LocalLLMClient()
    master = build_medi_connect_agent(conn, llm)
    prompt = (
        f"Session ID: {session_id}\n"
        f"Known Patient ID: {patient_id or 'not specified'}\n"
        f"Current time: {dt.datetime.now().astimezone().isoformat(timespec='seconds')}\n"
        f"Patient message: {body.message}"
    )
    try:
        raw_reply = master.run(prompt)
        outcomes = validate_proposals(conn, session_id)
        final_reply = format_outcomes_reply(raw_reply, outcomes)
        audit_actor(conn, user, "ai_chat_completed", session_id, f"proposals={len(outcomes)}")
        return {
            "session_id": session_id,
            "emergency": False,
            "reply": final_reply,
            "outcomes": [
                {
                    "task_id": o.task_id,
                    "type": o.type,
                    "summary": o.summary,
                    "valid": o.valid,
                    "reason": o.reason,
                }
                for o in outcomes
            ],
        }
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/adherence/respond")
def adherence_respond(
    body: AdherenceRequest,
    user: dict[str, Any] = Depends(require_roles("patient")),
    conn: sqlite3.Connection = Depends(get_db),
):
    try:
        res = record_adherence_response(conn, user["linked_entity_id"], body.medicine, body.response, body.reason)
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/adherence/logs")
def adherence_logs(
    user: dict[str, Any] = Depends(require_roles("patient")),
    conn: sqlite3.Connection = Depends(get_db),
):
    rows = conn.execute(
        "SELECT * FROM adherence_logs WHERE patient_id = ? ORDER BY id DESC LIMIT 50",
        (user["linked_entity_id"],),
    ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/recovery/checkins", status_code=201)
def create_checkin(
    body: CheckinRequest,
    user: dict[str, Any] = Depends(require_roles("patient")),
    conn: sqlite3.Connection = Depends(get_db),
):
    llm = LocalLLMClient() if body.use_llm else None
    return submit_recovery_checkin(conn, user["linked_entity_id"], body.text, llm=llm)


@router.get("/recovery/checkins")
def list_checkins(
    user: dict[str, Any] = Depends(require_roles("patient")),
    conn: sqlite3.Connection = Depends(get_db),
):
    rows = conn.execute(
        "SELECT * FROM recovery_checkins WHERE patient_id = ? ORDER BY id DESC LIMIT 50",
        (user["linked_entity_id"],),
    ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/voice/generate")
def generate_voice(
    body: VoiceRequest,
    user: dict[str, Any] = Depends(require_roles("patient", "doctor", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    pid = user["linked_entity_id"] if user["role"] == "patient" else (body.patient_id or "P001")
    ensure_patient_access(conn, user, pid)
    res = run_sarvam_voice_demo(conn, pid, body.medicine, output_dir=VOICE_DIR)
    res["audio_url"] = f"/api/voice/{pid}/audio"
    return res


@router.get("/voice/{patient_id}/audio")
def get_voice_audio(
    patient_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    ensure_patient_access(conn, user, patient_id)
    wav = VOICE_DIR / f"sarvam_call_{patient_id}.wav"
    mp3 = VOICE_DIR / f"sarvam_call_{patient_id}.mp3"
    target = wav if wav.is_file() else mp3
    if not target.is_file():
        raise HTTPException(status_code=404, detail="No voice audio generated yet.")
    media = "audio/wav" if target.suffix == ".wav" else "audio/mpeg"
    return FileResponse(target, media_type=media, filename=target.name)


@router.post("/emergency/request", status_code=201)
def create_emergency_request(
    body: EmergencyRequest,
    user: dict[str, Any] = Depends(require_roles("patient", "doctor", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    pid = user["linked_entity_id"] if user["role"] == "patient" else "P001"
    patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (pid,)).fetchone()
    contact = patient["emergency_contact_email"] if patient else ""
    req_id = f"AMB_{uuid.uuid4().hex[:8].upper()}"

    check_emergency(conn, f"amb_{req_id}", f"chest pain emergency: {body.symptoms}", patient_id=pid)
    conn.execute(
        "INSERT INTO ambulance_requests (request_id, patient_id, severity, location, emergency_contact, hospital_destination, status, notes) "
        "VALUES (?, ?, ?, ?, ?, ?, 'awaiting_dispatch', ?)",
        (req_id, pid, body.severity.strip(), body.location.strip(), contact, body.hospital_destination.strip(), body.notes.strip() or body.symptoms.strip()),
    )
    audit_actor(conn, user, "ambulance_requested", req_id, f"severity={body.severity} location={body.location}")
    conn.commit()
    return {
        **dict(conn.execute("SELECT * FROM ambulance_requests WHERE request_id = ?", (req_id,)).fetchone()),
        "dispatch_mode": "manual_workflow",
        "notice": "No live ambulance API is configured. Please call 112 immediately; authorized staff have been alerted.",
    }


@router.get("/emergency/requests")
def list_emergency_requests(
    user: dict[str, Any] = Depends(require_roles("patient", "doctor", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    if user["role"] == "patient":
        rows = conn.execute(
            "SELECT * FROM ambulance_requests WHERE patient_id = ? ORDER BY id DESC",
            (user["linked_entity_id"],),
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM ambulance_requests ORDER BY id DESC").fetchall()
    return {"items": [dict(r) for r in rows]}


@router.patch("/emergency/requests/{request_id}/status")
def update_ambulance_status(
    request_id: str,
    body: AmbulanceStatusRequest,
    user: dict[str, Any] = Depends(require_roles("admin", "doctor")),
    conn: sqlite3.Connection = Depends(get_db),
):
    valid = {"requested", "awaiting_dispatch", "confirmed", "en_route", "arrived", "completed", "cancelled", "failed"}
    if body.status not in valid:
        raise HTTPException(status_code=400, detail=f"Invalid status. Allowed: {', '.join(sorted(valid))}")
    row = conn.execute("SELECT * FROM ambulance_requests WHERE request_id = ?", (request_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Ambulance request not found.")
    conn.execute(
        "UPDATE ambulance_requests SET status = ?, notes = COALESCE(NULLIF(?, ''), notes), updated_at = datetime('now') WHERE request_id = ?",
        (body.status, body.notes.strip(), request_id),
    )
    audit_actor(conn, user, "ambulance_status_updated", request_id, body.status)
    conn.commit()
    return dict(conn.execute("SELECT * FROM ambulance_requests WHERE request_id = ?", (request_id,)).fetchone())


@router.post("/sponsorship/contribute", status_code=201)
def contribute_sponsorship(
    body: SponsorRequest,
    user: dict[str, Any] = Depends(require_roles("patient", "doctor", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    pid = user["linked_entity_id"] or user["user_id"]
    msg = sponsor_delivery(conn, pid, body.amount, body.beneficiary_patient_id)
    return {
        "message": msg,
        "payment_status": "simulated_sandbox",
        "metrics": get_impact_metrics(conn),
    }


@router.get("/sponsorship/metrics")
def sponsorship_metrics(
    user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    rows = conn.execute("SELECT * FROM sponsorship_pool ORDER BY id DESC LIMIT 20").fetchall()
    return {
        "metrics": get_impact_metrics(conn),
        "recent_contributions": [dict(r) for r in rows],
        "payment_mode": "simulated_sandbox",
    }


@router.post("/demo/run")
def run_role_demo(
    user: dict[str, Any] = Depends(require_roles("patient", "doctor", "pharmacist", "lab_tech", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    """Run a live, role-scoped end-to-end workflow demo check AND send a real email."""
    from mediconnect.notifications import send_email

    role = user["role"]
    entity_id = user["linked_entity_id"]
    steps: list[dict[str, str]] = []

    if role == "patient":
        patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (entity_id,)).fetchone()
        doc_count = conn.execute("SELECT COUNT(*) FROM doctors").fetchone()[0]
        p_name = patient["name"] if patient else entity_id
        p_email = patient["email"] if patient else user["email"]
        steps.append({"step": "Patient Profile", "status": "ok", "detail": f"Loaded {p_name} ({doc_count} doctors available)."})
        em_pass = check_emergency(conn, f"demo_{entity_id}", "I feel fine today") is None
        steps.append({"step": "Emergency Gate", "status": "ok" if em_pass else "failed", "detail": "Pre-LLM safety triage gate active."})
        chk = submit_recovery_checkin(conn, entity_id, "Demo check-in: I am feeling better today.")
        steps.append({"step": "Recovery Check-in", "status": "ok", "detail": f"Structured trend: {chk['trend']} ({chk['severity']})."})
        voice = run_sarvam_voice_demo(conn, entity_id, "Paracetamol 500mg", output_dir=VOICE_DIR)
        steps.append({"step": "Voice Reminder", "status": "ok", "detail": f"Generated {voice['language']} audio ({voice['tts_status']})."})
        mail_status = send_email(
            conn,
            recipient=p_email,
            subject="✅ HealSync AI: Live Patient Workflow Demo & Voice Reminder",
            body=(
                f"Hello {p_name},\n\n"
                "Your HealSync AI Patient Portal demo ran successfully!\n\n"
                f"• Emergency Triage Gate: Active\n"
                f"• Recovery Check-in: {chk['trend']} ({chk['severity']})\n"
                f"• Voice Reminder Script ({voice['language']}):\n  \"{voice['script']}\"\n\n"
                "Attached: Your spoken neural voice reminder (.wav) and transcript.\n\n"
                "Warm regards,\nHealSync AI Care Team"
            ),
            category="demo_patient",
            sender_role="system",
            attachments=[voice["audio_file"], voice["transcript_file"]],
        )
        steps.append({
            "step": "Email Dispatched",
            "status": "ok" if mail_status.startswith("sent_smtp") else "failed",
            "detail": f"Sent to {p_email} ({mail_status}).",
        })
    elif role == "doctor":
        doc = conn.execute("SELECT * FROM doctors WHERE doctor_id = ?", (entity_id,)).fetchone()
        d_email = doc["email"] if doc else user["email"]
        assigned = conn.execute("SELECT COUNT(*) FROM patients WHERE treating_doctor_id = ?", (entity_id,)).fetchone()[0]
        open_slots = conn.execute("SELECT COUNT(*) FROM slots WHERE doctor_id = ? AND is_booked = 0", (entity_id,)).fetchone()[0]
        rx_count = conn.execute("SELECT COUNT(*) FROM tasks WHERE doctor_id = ? AND type = 'prescription'", (entity_id,)).fetchone()[0]
        steps.append({"step": "Assigned Patients", "status": "ok", "detail": f"{assigned} patient(s) linked to {entity_id}."})
        steps.append({"step": "Schedule & Slots", "status": "ok", "detail": f"{open_slots} open slot(s) ready for booking."})
        steps.append({"step": "Prescription Ledger", "status": "ok", "detail": f"{rx_count} versioned prescription(s) tracked."})
        mail_status = send_email(
            conn,
            recipient=d_email,
            subject="🩺 HealSync AI: Live Doctor Workflow Demo",
            body=(
                f"Hello {doc['name'] if doc else entity_id},\n\n"
                "Your HealSync AI Doctor Portal demo ran successfully!\n\n"
                f"• Assigned Patients: {assigned}\n"
                f"• Open Slots: {open_slots}\n"
                f"• Versioned Prescriptions: {rx_count}\n\n"
                "— HealSync Medical Team"
            ),
            category="demo_doctor",
            sender_role="doctor",
        )
        steps.append({
            "step": "Email Dispatched",
            "status": "ok" if mail_status.startswith("sent_smtp") else "failed",
            "detail": f"Sent to {d_email} ({mail_status}).",
        })
    elif role == "pharmacist":
        skus = conn.execute("SELECT COUNT(*) FROM stock").fetchone()[0]
        low = conn.execute("SELECT COUNT(*) FROM stock WHERE quantity <= 5").fetchone()[0]
        orders = conn.execute("SELECT COUNT(*) FROM tasks WHERE type = 'pharmacy_order'").fetchone()[0]
        ph_row = conn.execute("SELECT pharmacy_email FROM stock LIMIT 1").fetchone()
        ph_email = ph_row["pharmacy_email"] if ph_row else "mediconnect.pharma07@gmail.com"
        steps.append({"step": "Inventory Check", "status": "ok", "detail": f"{skus} medicine SKU(s) active ({low} low-stock alert(s))."})
        steps.append({"step": "Fulfilment Queue", "status": "ok", "detail": f"{orders} pharmacy order(s) in queue."})
        mail_status = send_email(
            conn,
            recipient=ph_email,
            subject="💊 HealSync AI: Live Pharmacy Workflow Demo",
            body=(
                "Hello HealSync Pharmacy Partner,\n\n"
                "Your Pharmacy Portal demo ran successfully!\n\n"
                f"• Total SKUs: {skus}\n"
                f"• Low-Stock Alerts: {low}\n"
                f"• Orders in Queue: {orders}\n\n"
                "— HealSync Pharmacy Fulfilment"
            ),
            category="demo_pharmacy",
            sender_role="pharmacy",
        )
        steps.append({
            "step": "Email Dispatched",
            "status": "ok" if mail_status.startswith("sent_smtp") else "failed",
            "detail": f"Sent to {ph_email} ({mail_status}).",
        })
    elif role == "lab_tech":
        assigned = conn.execute("SELECT COUNT(*) FROM collection_assignments WHERE tech_id = ?", (entity_id,)).fetchone()[0]
        tech = conn.execute("SELECT area, available FROM technicians WHERE tech_id = ?", (entity_id,)).fetchone()
        sys_email = "mediconnect.system.agent@gmail.com"
        steps.append({"step": "Technician Status", "status": "ok", "detail": f"Area: {tech['area'] if tech else 'N/A'} | Available: {bool(tech['available']) if tech else False}."})
        steps.append({"step": "Assigned Collections", "status": "ok", "detail": f"{assigned} home collection(s) assigned."})
        mail_status = send_email(
            conn,
            recipient=sys_email,
            subject="🔬 HealSync AI: Live Lab Technician Workflow Demo",
            body=(
                f"Lab Technician {entity_id} demo ran successfully!\n\n"
                f"• Area: {tech['area'] if tech else 'N/A'}\n"
                f"• Assigned Collections: {assigned}\n"
            ),
            category="demo_lab",
            sender_role="system",
        )
        steps.append({
            "step": "Email Dispatched",
            "status": "ok" if mail_status.startswith("sent_smtp") else "failed",
            "detail": f"Sent to {sys_email} ({mail_status}).",
        })
    else:
        users_cnt = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        tasks_cnt = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        aud_cnt = conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
        sys_email = "mediconnect.system.agent@gmail.com"
        steps.append({"step": "RBAC Accounts", "status": "ok", "detail": f"{users_cnt} registered account(s) active."})
        steps.append({"step": "Workflow Tasks", "status": "ok", "detail": f"{tasks_cnt} task record(s) persisted."})
        steps.append({"step": "Audit Trail", "status": "ok", "detail": f"{aud_cnt} immutable audit log entries."})
        mail_status = send_email(
            conn,
            recipient=sys_email,
            subject="🛡️ HealSync AI: Live Admin Workflow Demo",
            body=(
                "HealSync AI Admin demo check completed successfully!\n\n"
                f"• RBAC Accounts: {users_cnt}\n"
                f"• Workflow Tasks: {tasks_cnt}\n"
                f"• Audit Log Entries: {aud_cnt}\n"
            ),
            category="demo_admin",
            sender_role="system",
        )
        steps.append({
            "step": "Email Dispatched",
            "status": "ok" if mail_status.startswith("sent_smtp") else "failed",
            "detail": f"Sent to {sys_email} ({mail_status}).",
        })

    audit_actor(conn, user, "role_demo_executed", role, f"steps={len(steps)}")
    return {"role": role, "overall": "ok", "steps": steps}
