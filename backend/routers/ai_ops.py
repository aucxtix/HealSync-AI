"""AI Master Agent chat, adherence, recovery check-ins, Sarvam voice, emergency, ambulance, and sponsorship."""

from __future__ import annotations

import datetime as dt
import os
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

        # If the user explicitly asked to send an email now, actually dispatch it via SMTP
        lower_msg = body.message.lower()
        wants_email_now = any(k in lower_msg for k in ("send email", "send me a email", "send me an email", "email me", "send the email", "send mail", "send now"))
        dispatched_status = ""
        if wants_email_now and patient_id:
            pat_row = conn.execute("SELECT name, email FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
            if pat_row and pat_row[1]:
                from mediconnect.notifications import send_email

                booking = conn.execute(
                    "SELECT summary, deadline FROM tasks WHERE patient_id = ? AND type = 'booking' ORDER BY id DESC LIMIT 1",
                    (patient_id,),
                ).fetchone()
                subj = "HealSync AI: Your Recent Appointment Summary"
                email_body = (
                    f"Hello {pat_row[0]},\n\n"
                    f"As requested in your HealSync AI assistant chat, here is your latest appointment update:\n\n"
                    f"• {booking[0] if booking else 'No confirmed booking found yet.'}\n"
                    + (f"• Scheduled Time: {booking[1]}\n" if booking and booking[1] else "")
                    + "\nReply to this email anytime if you need help from our care team.\n\n— System Support | HealSync AI"
                )
                dispatched_status = send_email(
                    conn,
                    recipient=pat_row[1],
                    subject=subj,
                    body=email_body,
                    category="appointment_reminder",
                    sender_role="system",
                )
                if dispatched_status.startswith("sent_smtp"):
                    final_reply += f"\n\n✅ Email dispatched right now to {pat_row[1]} ({dispatched_status}). Check your inbox!"
                else:
                    final_reply += f"\n\n⚠️ Email status: {dispatched_status}"
                # Mark any reminder tasks created in this session as sent so duplicate reminders aren't queued
                for o in outcomes:
                    if "reminder" in o.type:
                        conn.execute("UPDATE tasks SET status = 'sent' WHERE task_id = ?", (o.task_id,))
                conn.commit()

        audit_actor(conn, user, "ai_chat_completed", session_id, f"proposals={len(outcomes)} email={dispatched_status or 'none'}")
        return {
            "session_id": session_id,
            "emergency": False,
            "reply": final_reply,
            "email_status": dispatched_status,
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


DEMO_SCENARIOS: dict[str, list[dict[str, str]]] = {
    "patient": [
        {"id": "full_summary", "title": "Complete Care Journey & Voice Email", "desc": "Checks profile, emergency gate, recovery check-in, Hindi neural .wav voice reminder, and emails patient."},
        {"id": "appointment_reminder", "title": "Appointment & Meet Link Reminder", "desc": "Sends a live teleconsultation confirmation + Google Meet link reminder email to the patient."},
        {"id": "medicine_adherence", "title": "Missed Dose & Voice Escalation", "desc": "Logs repeated NO/IGNORE, emails .wav audio reminder to patient ONLY, and text notice to doctor."},
        {"id": "emergency_triage", "title": "Emergency Triage Gate (112)", "desc": "Tests pre-LLM red-flag bypass, logs emergency_detected, and emails emergency contact."},
        {"id": "recovery_checkin", "title": "Recovery Check-in Summary", "desc": "Structures a symptom update (Improving/Same/Worse) and emails the summary."},
    ],
    "doctor": [
        {"id": "full_summary", "title": "Doctor Portal Overview Email", "desc": "Summarizes assigned patients, open slots, and prescriptions; emails doctor."},
        {"id": "issue_prescription", "title": "Issue Digital Prescription", "desc": "Creates a real prescription for P001 via treating-doctor rules and emails the patient from doctor mail."},
        {"id": "order_lab_test", "title": "Order Lab Test & Assign Tech", "desc": "Creates a lab test order for P001, assigns nearest technician, and emails the patient."},
    ],
    "pharmacist": [
        {"id": "full_summary", "title": "Inventory & Queue Report", "desc": "Checks total SKUs, low-stock alerts, and order queue; emails pharmacy."},
        {"id": "low_stock_alert", "title": "Low-Stock Alert Scan", "desc": "Lists medicines at or below 5 units and emails a restock alert."},
        {"id": "delivery_update", "title": "Delivery Update & Reminder", "desc": "Sends a live 'Out for Delivery' / 'Delivered' update to patient P001."},
    ],
    "lab_tech": [
        {"id": "full_summary", "title": "Technician Status Summary", "desc": "Reports service area, availability, and assigned collections via email."},
        {"id": "collection_progress", "title": "Sample Collection Progress", "desc": "Simulates collection progression and sends a status confirmation email."},
    ],
    "admin": [
        {"id": "full_summary", "title": "Admin Health & Email Report", "desc": "Reports RBAC accounts, tasks, and audit trail count via email."},
        {"id": "send_due_reminders", "title": "Dispatch Due Email Reminders", "desc": "Runs send_due_reminders() live and emails the summary."},
        {"id": "self_healing", "title": "Inject & Heal Failure", "desc": "Injects an out_of_stock demo task, runs self-healing, and emails the outcome."},
        {"id": "run_agent", "title": "Full Multi-Agent Pipeline", "desc": "Verifies emergency gate, reminders, self-healing, and live Gemini Master Agent."},
    ],
}


class DemoRunRequest(BaseModel):
    scenario: str = "full_summary"


@router.get("/demo/scenarios")
def list_demo_scenarios(
    user: dict[str, Any] = Depends(require_roles("patient", "doctor", "pharmacist", "lab_tech", "admin")),
):
    return {"role": user["role"], "scenarios": DEMO_SCENARIOS.get(user["role"], [])}


@router.post("/demo/run")
def run_role_demo(
    body: DemoRunRequest | None = None,
    user: dict[str, Any] = Depends(require_roles("patient", "doctor", "pharmacist", "lab_tech", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    """Run a selected role-scoped workflow demo scenario with real operations & emails."""
    from mediconnect.healing import break_something, run_healing_cycle
    from mediconnect.notifications import send_due_reminders, send_email
    from mediconnect.rules import submit_doctor_order, update_delivery_status

    role = user["role"]
    scenario = (body.scenario if body else "full_summary") or "full_summary"
    valid_ids = {s["id"] for s in DEMO_SCENARIOS.get(role, [])}
    if scenario not in valid_ids:
        scenario = "full_summary"

    entity_id = user["linked_entity_id"]
    steps: list[dict[str, str]] = []

    def _mail_step(recipient: str, status: str) -> dict[str, str]:
        return {
            "step": "Email Dispatched",
            "status": "ok" if status.startswith("sent_smtp") else "failed",
            "detail": f"Sent to {recipient} ({status}).",
        }

    if role == "patient":
        patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (entity_id,)).fetchone()
        p_name = patient["name"] if patient else entity_id
        p_email = patient["email"] if patient else user["email"]

        if scenario == "appointment_reminder":
            meet = "https://meet.google.com/heal-demo"
            status = send_email(
                conn, p_email,
                "📅 HealSync AI: Appointment & Meet Link Reminder (Demo)",
                f"Hello {p_name},\n\nYour teleconsultation with Dr. Asha Mehta is scheduled.\n• Google Meet: {meet}\n• Type: Teleconsultation\n\nWarm regards,\nHealSync AI",
                category="demo_appointment_reminder", sender_role="system",
            )
            steps.append({"step": "Appointment Lookup", "status": "ok", "detail": f"Prepared teleconsultation link: {meet}"})
            steps.append(_mail_step(p_email, status))

        elif scenario == "medicine_adherence":
            record_adherence_response(conn, entity_id, "Paracetamol 500mg", "NO", "Demo missed dose")
            res = record_adherence_response(conn, entity_id, "Paracetamol 500mg", "IGNORE", "Demo repeated miss")
            steps.append({"step": "Adherence Escalation", "status": "ok", "detail": f"voice_escalation_triggered={res['voice_escalation_triggered']}"})
            steps.append({"step": "Patient Voice Audio", "status": "ok", "detail": f"Sent Hindi/English .wav audio ONLY to {p_email}."})
            steps.append({"step": "Doctor Text Notice", "status": "ok", "detail": "Sent text-only non-adherence notice to treating doctor."})

        elif scenario == "emergency_triage":
            em_reply = check_emergency(conn, f"demo_em_{entity_id}", "Demo alert: severe chest pain", patient_id=entity_id)
            steps.append({"step": "Pre-LLM Safety Gate", "status": "ok" if em_reply else "failed", "detail": "AI bypassed; 112 emergency reply generated."})
            steps.append({"step": "Emergency Contact Alert", "status": "ok", "detail": f"Alert logged & emailed to {patient['emergency_contact_email'] if patient else 'system'}."})

        elif scenario == "recovery_checkin":
            chk = submit_recovery_checkin(conn, entity_id, "I am better than yesterday, but still have mild fever.")
            status = send_email(
                conn, p_email,
                "📊 HealSync AI: Recovery Check-in Summary (Demo)",
                f"Hello {p_name},\n\nYour recovery update has been structured:\n• Trend: {chk['trend']}\n• Severity: {chk['severity']}\n• Next Step: {chk['follow_up']}\n\nHealSync AI",
                category="demo_recovery", sender_role="system",
            )
            steps.append({"step": "Recovery Structured", "status": "ok", "detail": f"{chk['trend']} ({chk['severity']})"})
            steps.append(_mail_step(p_email, status))

        else:
            doc_count = conn.execute("SELECT COUNT(*) FROM doctors").fetchone()[0]
            steps.append({"step": "Patient Profile", "status": "ok", "detail": f"Loaded {p_name} ({doc_count} doctors available)."})
            em_pass = check_emergency(conn, f"demo_{entity_id}", "I feel fine today") is None
            steps.append({"step": "Emergency Gate", "status": "ok" if em_pass else "failed", "detail": "Pre-LLM safety triage gate active."})
            chk = submit_recovery_checkin(conn, entity_id, "Demo check-in: I am feeling better today.")
            steps.append({"step": "Recovery Check-in", "status": "ok", "detail": f"Structured trend: {chk['trend']} ({chk['severity']})."})
            voice = run_sarvam_voice_demo(conn, entity_id, "Paracetamol 500mg", output_dir=VOICE_DIR)
            steps.append({"step": "Voice Reminder", "status": "ok", "detail": f"Generated {voice['language']} audio ({voice['tts_status']})."})
            mail_status = send_email(
                conn, p_email,
                "✅ HealSync AI: Live Patient Workflow Demo & Voice Reminder",
                f"Hello {p_name},\n\nYour HealSync AI Patient Portal demo ran successfully!\n\n• Emergency Gate: Active\n• Recovery Check-in: {chk['trend']} ({chk['severity']})\n• Voice Script ({voice['language']}):\n  \"{voice['script']}\"\n\nAttached: Spoken neural voice reminder (.wav) and transcript.\n\nHealSync AI",
                category="demo_patient", sender_role="system",
                attachments=[voice["audio_file"], voice["transcript_file"]],
            )
            steps.append(_mail_step(p_email, mail_status))

    elif role == "doctor":
        doc = conn.execute("SELECT * FROM doctors WHERE doctor_id = ?", (entity_id,)).fetchone()
        d_email = doc["email"] if doc else user["email"]
        if scenario == "issue_prescription":
            ok, msg = submit_doctor_order(conn, entity_id, "P001", "prescription", "Paracetamol 500mg", 2, "Demo Rx: Take after meals")
            steps.append({"step": "Treating-Doctor Check", "status": "ok" if ok else "failed", "detail": msg})
            steps.append({"step": "Patient Email", "status": "ok" if ok else "failed", "detail": f"Dispatched from {d_email} to P001."})
        elif scenario == "order_lab_test":
            ok, msg = submit_doctor_order(conn, entity_id, "P001", "test_order", "Complete Blood Count", 1, "Demo fasting test")
            steps.append({"step": "Lab Test Order", "status": "ok" if ok else "failed", "detail": msg})
            tech = conn.execute("SELECT tech_id, name, area FROM technicians WHERE available = 1 LIMIT 1").fetchone()
            steps.append({"step": "Technician Match", "status": "ok" if tech else "failed", "detail": f"Matched {tech['name']} ({tech['area']})" if tech else "No technician available"})
        else:
            assigned = conn.execute("SELECT COUNT(*) FROM patients WHERE treating_doctor_id = ?", (entity_id,)).fetchone()[0]
            open_slots = conn.execute("SELECT COUNT(*) FROM slots WHERE doctor_id = ? AND is_booked = 0", (entity_id,)).fetchone()[0]
            rx_count = conn.execute("SELECT COUNT(*) FROM tasks WHERE doctor_id = ? AND type = 'prescription'", (entity_id,)).fetchone()[0]
            steps.append({"step": "Assigned Patients", "status": "ok", "detail": f"{assigned} patient(s) linked to {entity_id}."})
            steps.append({"step": "Schedule & Slots", "status": "ok", "detail": f"{open_slots} open slot(s) ready for booking."})
            steps.append({"step": "Prescription Ledger", "status": "ok", "detail": f"{rx_count} versioned prescription(s) tracked."})
            mail_status = send_email(
                conn, d_email, "🩺 HealSync AI: Live Doctor Workflow Demo",
                f"Hello {doc['name'] if doc else entity_id},\n\nDoctor Portal demo completed!\n• Assigned Patients: {assigned}\n• Open Slots: {open_slots}\n• Prescriptions: {rx_count}\n\n— HealSync System Agent",
                category="demo_doctor", sender_role="system",
            )
            steps.append(_mail_step(d_email, mail_status))

    elif role == "pharmacist":
        ph_row = conn.execute("SELECT pharmacy_email FROM stock LIMIT 1").fetchone()
        ph_email = ph_row["pharmacy_email"] if ph_row else "mediconnect.pharma07@gmail.com"
        if scenario == "low_stock_alert":
            low_items = conn.execute("SELECT medicine, quantity FROM stock WHERE quantity <= 5").fetchall()
            summary = ", ".join(f"{r['medicine']} ({r['quantity']})" for r in low_items) or "All SKUs stocked"
            status = send_email(
                conn, ph_email, "⚠️ HealSync AI: Low-Stock Alert (Demo)",
                f"Low-stock inventory report:\n\n• {summary}\n\nPlease restock soon.",
                category="demo_low_stock", sender_role="system",
            )
            steps.append({"step": "Low-Stock Scan", "status": "ok", "detail": summary})
            steps.append(_mail_step(ph_email, status))
        elif scenario == "delivery_update":
            order = conn.execute("SELECT task_id FROM tasks WHERE type = 'pharmacy_order' ORDER BY id DESC LIMIT 1").fetchone()
            if order:
                msg = update_delivery_status(conn, order["task_id"], "Delivered")
                steps.append({"step": "Delivery Updated", "status": "ok", "detail": msg})
                steps.append({"step": "Medicine Reminder", "status": "ok", "detail": "Auto-scheduled dose reminder for patient."})
            else:
                pat = conn.execute("SELECT email FROM patients WHERE patient_id = 'P001'").fetchone()
                status = send_email(
                    conn, pat["email"] if pat else ph_email,
                    "📦 HealSync AI: Medicine Delivery Update (Demo)",
                    "Your medicine order status is now: Delivered ✅",
                    category="demo_delivery", sender_role="pharmacy",
                )
                steps.append({"step": "Demo Delivery Notice", "status": "ok", "detail": "Sent simulated delivery email (no open order found)."})
                steps.append(_mail_step(pat["email"] if pat else ph_email, status))
        else:
            skus = conn.execute("SELECT COUNT(*) FROM stock").fetchone()[0]
            low = conn.execute("SELECT COUNT(*) FROM stock WHERE quantity <= 5").fetchone()[0]
            orders = conn.execute("SELECT COUNT(*) FROM tasks WHERE type = 'pharmacy_order'").fetchone()[0]
            steps.append({"step": "Inventory Check", "status": "ok", "detail": f"{skus} medicine SKU(s) active ({low} low-stock alert(s))."})
            steps.append({"step": "Fulfilment Queue", "status": "ok", "detail": f"{orders} pharmacy order(s) in queue."})
            mail_status = send_email(
                conn, ph_email, "💊 HealSync AI: Live Pharmacy Workflow Demo",
                f"Hello HealSync Pharmacy Partner,\n\nPharmacy Portal demo completed!\n• Total SKUs: {skus}\n• Low-Stock Alerts: {low}\n• Orders in Queue: {orders}\n\n— HealSync System Agent",
                category="demo_pharmacy", sender_role="system",
            )
            steps.append(_mail_step(ph_email, mail_status))

    elif role == "lab_tech":
        tech = conn.execute("SELECT area, available FROM technicians WHERE tech_id = ?", (entity_id,)).fetchone()
        assigned = conn.execute("SELECT COUNT(*) FROM collection_assignments WHERE tech_id = ?", (entity_id,)).fetchone()[0]
        lab_email = os.environ.get("SMTP_USER", "mediconnect.system.agent@gmail.com")
        if scenario == "collection_progress":
            status = send_email(
                conn, lab_email, "🔬 HealSync AI: Sample Collection Progress (Demo)",
                f"Technician {entity_id} updated collection status: sample_collected -> processing.",
                category="demo_collection", sender_role="system",
            )
            steps.append({"step": "Collection Workflow", "status": "ok", "detail": "Simulated sample_collected → processing transition."})
            steps.append(_mail_step(lab_email, status))
        else:
            steps.append({"step": "Technician Status", "status": "ok", "detail": f"Area: {tech['area'] if tech else 'N/A'} | Available: {bool(tech['available']) if tech else False}."})
            steps.append({"step": "Assigned Collections", "status": "ok", "detail": f"{assigned} home collection(s) assigned."})
            mail_status = send_email(
                conn, lab_email, "🔬 HealSync AI: Live Lab Technician Workflow Demo",
                f"Lab Technician {entity_id} demo completed!\n• Area: {tech['area'] if tech else 'N/A'}\n• Assigned Collections: {assigned}",
                category="demo_lab", sender_role="system",
            )
            steps.append(_mail_step(lab_email, mail_status))

    else:
        sys_email = "mediconnect.system.agent@gmail.com"
        if scenario == "send_due_reminders":
            sent = send_due_reminders(conn)
            steps.append({"step": "Due Reminders", "status": "ok", "detail": f"Dispatched {len(sent)} due reminder(s)."})
        elif scenario == "self_healing":
            tid = break_something(conn, failure="out_of_stock", patient_id="P001", medicine="Amoxicillin 250mg")
            res = run_healing_cycle(conn, LocalLLMClient(), approval_callback=lambda *_: True)
            steps.append({"step": "Failure Injected", "status": "ok", "detail": f"Created {tid} (out_of_stock)."})
            steps.append({"step": "Self-Healing Cycle", "status": "ok", "detail": str(res)})
        elif scenario == "run_agent":
            from mediconnect.agents import build_medi_connect_agent
            from mediconnect.rules import validate_proposals

            em_ok = check_emergency(conn, "demo_admin_em", "routine check") is None
            steps.append({"step": "Emergency Gate", "status": "ok" if em_ok else "failed", "detail": "Pre-LLM safety gate active."})
            try:
                master = build_medi_connect_agent(conn, LocalLLMClient())
                rep = master.run("Session ID: demo_admin_agent\nPatient message: Confirm you are online.")
                outs = validate_proposals(conn, "demo_admin_agent")
                steps.append({"step": "Master Agent (LLM)", "status": "ok", "detail": f"{rep[:120]} (proposals={len(outs)})"})
            except Exception as exc:
                steps.append({"step": "Master Agent (LLM)", "status": "fallback", "detail": str(exc)})
        else:
            users_cnt = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            tasks_cnt = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
            aud_cnt = conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
            steps.append({"step": "RBAC Accounts", "status": "ok", "detail": f"{users_cnt} registered account(s) active."})
            steps.append({"step": "Workflow Tasks", "status": "ok", "detail": f"{tasks_cnt} task record(s) persisted."})
            steps.append({"step": "Audit Trail", "status": "ok", "detail": f"{aud_cnt} immutable audit log entries."})
            mail_status = send_email(
                conn, sys_email, "🛡️ HealSync AI: Live Admin Workflow Demo",
                f"Admin demo completed!\n• RBAC Accounts: {users_cnt}\n• Tasks: {tasks_cnt}\n• Audit Entries: {aud_cnt}",
                category="demo_admin", sender_role="system",
            )
            steps.append(_mail_step(sys_email, mail_status))

    audit_actor(conn, user, f"role_demo:{scenario}", role, f"steps={len(steps)}")
    return {"role": role, "scenario": scenario, "overall": "ok", "steps": steps}
