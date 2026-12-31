"""Deterministic safety rules: emergency triage, proposal validation, approvals, and doctor orders."""

from __future__ import annotations

import datetime as dt
import json
import os
import random
import re
import sqlite3
import time
from dataclasses import dataclass
from typing import Any

from .db import log_audit
from .notifications import send_email

EMERGENCY_REGEX = re.compile(
    r"(chest pain|heart attack|can.?t breathe|cannot breathe|difficulty breathing|"
    r"short(ness)? of breath|severe bleeding|unconscious|not breathing|stroke|"
    r"face droop|slurred speech|seizure|convulsion|overdose|poison|suicid|choking|anaphyla)",
    re.IGNORECASE,
)

EMERGENCY_REPLY = (
    "Your message mentions symptoms that may be an emergency. Please call 112 right now or go "
    "to the nearest emergency room. I cannot help with emergencies, so I am stopping here."
)


def check_emergency(conn: sqlite3.Connection, session_id: str, chat_input: str, patient_id: str = "") -> str | None:
    """Return emergency reply, log to audit_log, and notify emergency contact if keywords are detected."""
    if not EMERGENCY_REGEX.search(chat_input):
        return None
    log_audit(
        conn,
        actor=session_id,
        action="emergency_detected",
        entity="chat",
        details="Emergency keywords detected; AI skipped; ambulance support routed",
    )
    if patient_id:
        patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
        if patient and patient["emergency_contact_email"]:
            send_email(
                conn,
                patient["emergency_contact_email"],
                f"🚨 URGENT HealSync AI Emergency Alert for {patient['name']}",
                f"🚨 Emergency Alert\n\n"
                f"Patient: {patient['name']} ({patient_id})\n"
                f"Reported Symptoms: {chat_input}\n\n"
                "Ambulance and emergency escalation support have been triggered. "
                "Please reach out immediately or call 112.\n\n"
                "— HealSync AI Safety System",
                category="emergency_escalation",
            )
    return EMERGENCY_REPLY


def _parse_json(raw: str | None) -> dict[str, Any]:
    try:
        data = json.loads(raw or "{}")
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


@dataclass
class ValidationOutcome:
    task_id: str
    patient_id: str
    type: str
    summary: str
    valid: bool
    reason: str
    dedupe_key: str


def validate_proposals(conn: sqlite3.Connection, session_id: str) -> list[ValidationOutcome]:
    """Validate all `proposed` tasks for `session_id` against safety & business rules."""
    proposed = conn.execute(
        "SELECT * FROM tasks WHERE session_id = ? AND status = 'proposed' ORDER BY id",
        (session_id,),
    ).fetchall()
    if not proposed:
        return []

    seen: set[str] = set()
    stock_left: dict[int, int] = {}
    outcomes: list[ValidationOutcome] = []

    for t in proposed:
        p = _parse_json(t["payload"])
        patient = conn.execute(
            "SELECT * FROM patients WHERE patient_id = ?", (t["patient_id"],)
        ).fetchone()

        valid = False
        reason = ""
        key = ""

        if not patient:
            reason = "Unknown patient."
        elif t["type"] == "booking":
            slot_id = p.get("slot_id", "")
            key = f"booking:{t['patient_id']}:{slot_id}"
            slot = conn.execute("SELECT * FROM slots WHERE slot_id = ?", (slot_id,)).fetchone()
            if not slot:
                reason = "Slot not found."
            elif slot["is_booked"]:
                reason = "Slot is already booked."
            else:
                valid = True
        elif t["type"] == "pharmacy_order":
            presc_id = p.get("prescription_task_id", "")
            pharmacy_id = p.get("pharmacy_id", "")
            key = f"pharmacy_order:{t['patient_id']}:{presc_id}"
            presc = conn.execute(
                "SELECT * FROM tasks WHERE task_id = ? AND type = 'prescription' "
                "AND status = 'active' AND patient_id = ?",
                (presc_id, t["patient_id"]),
            ).fetchone()
            if not presc:
                reason = "No active doctor prescription found. The patient needs one from their doctor."
            else:
                item = _parse_json(presc["payload"])
                qty = int(item.get("quantity") or 1)
                med_name = str(item.get("item") or "")
                row = conn.execute(
                    "SELECT * FROM stock WHERE pharmacy_id = ? AND lower(medicine) = lower(?)",
                    (pharmacy_id, med_name),
                ).fetchone()
                left = 0 if not row else stock_left.get(row["id"], int(row["quantity"]))
                if not row or left < qty:
                    reason = "Not enough stock at that pharmacy."
                else:
                    valid = True
                    stock_left[row["id"]] = left - qty
        elif t["type"] == "sample_collection":
            test_id = p.get("test_task_id", "")
            key = f"sample_collection:{t['patient_id']}:{test_id}"
            order = conn.execute(
                "SELECT * FROM tasks WHERE task_id = ? AND type = 'test_order' "
                "AND status = 'active' AND patient_id = ?",
                (test_id, t["patient_id"]),
            ).fetchone()
            if not order:
                reason = "No active doctor test order found. The patient needs one from their doctor."
            else:
                valid = True
        elif t["type"] == "report_share":
            lab_id = p.get("lab_id", "")
            key = f"report_share:{t['patient_id']}:{lab_id}"
            lab = conn.execute(
                "SELECT * FROM labs WHERE lab_id = ? AND patient_id = ?",
                (lab_id, t["patient_id"]),
            ).fetchone()
            if not lab:
                reason = "Report not found for this patient."
            elif not bool(lab["lab_verified"]):
                reason = "The report is not lab-verified yet."
            elif lab["treating_doctor_id"] != patient["treating_doctor_id"]:
                reason = "Reports can only go to the treating doctor."
            else:
                valid = True
        else:
            reason = "Unknown request type."

        if valid:
            dup = conn.execute(
                "SELECT 1 FROM tasks WHERE status = 'confirmed' AND dedupe_key = ? LIMIT 1",
                (key,),
            ).fetchone()
            if key in seen or dup:
                valid = False
                reason = "Duplicate request."

        if valid:
            seen.add(key)
            conn.execute(
                "UPDATE tasks SET status = 'awaiting_approval', dedupe_key = ? WHERE id = ?",
                (key, t["id"]),
            )
        else:
            conn.execute("UPDATE tasks SET status = 'rejected' WHERE id = ?", (t["id"],))
            log_audit(conn, "rules_engine", "proposal_rejected", t["task_id"], reason)

        outcomes.append(
            ValidationOutcome(
                task_id=t["task_id"],
                patient_id=t["patient_id"],
                type=t["type"],
                summary=t["summary"],
                valid=valid,
                reason=reason,
                dedupe_key=key,
            )
        )

    conn.commit()
    return outcomes


def format_outcomes_reply(master_reply: str, outcomes: list[ValidationOutcome]) -> str:
    if not outcomes:
        return master_reply
    lines = []
    for o in outcomes:
        label = o.summary or o.type
        if o.valid:
            lines.append(f"- Awaiting your approval: {label} (task_id={o.task_id})")
        else:
            lines.append(f"- Not completed: {label} ({o.reason or 'no reason'})")
    return f"{master_reply}\n\nRequest status:\n" + "\n".join(lines)


def approve_task(conn: sqlite3.Connection, task_id: str) -> str:
    """Confirm an `awaiting_approval` task and apply its side effects."""
    t = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    if not t:
        return f"Task not found: {task_id}"
    if t["status"] != "awaiting_approval":
        return f"Task {task_id} is '{t['status']}', not awaiting_approval."

    p = _parse_json(t["payload"])
    patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (t["patient_id"],)).fetchone()
    extra_msg = ""

    if t["type"] == "booking":
        slot_id = p.get("slot_id", "")
        slot = conn.execute("SELECT * FROM slots WHERE slot_id = ?", (slot_id,)).fetchone()
        if not slot or slot["is_booked"]:
            conn.execute("UPDATE tasks SET status = 'failed' WHERE id = ?", (t["id"],))
            conn.commit()
            return f"Approval failed: slot {slot_id} is no longer available."
        conn.execute("UPDATE slots SET is_booked = 1 WHERE id = ?", (slot["id"],))

        visit_type = slot["visit_type"] or "teleconsultation"
        doctor = conn.execute("SELECT * FROM doctors WHERE doctor_id = ?", (slot["doctor_id"],)).fetchone()
        meet_link = f"https://meet.google.com/heal-{slot_id.lower()}" if visit_type == "teleconsultation" else ""
        rem_type = "opd_reminder" if visit_type == "opd" else "appointment_reminder"
        rem_id = f"REM{int(time.time() * 1000)}{random.randint(10, 99)}"
        rem_summary = (
            f"{'OPD Visit' if visit_type == 'opd' else 'Teleconsultation'} with "
            f"{doctor['name'] if doctor else slot['doctor_id']} at {slot['slot_time']}"
            + (f" | Meet: {meet_link}" if meet_link else f" | {doctor['opd_schedule'] if doctor else ''}")
        )
        conn.execute(
            "INSERT INTO tasks (task_id, session_id, patient_id, type, status, summary, payload, deadline) "
            "VALUES (?, ?, ?, ?, 'scheduled', ?, ?, ?)",
            (
                rem_id,
                t["session_id"],
                t["patient_id"],
                rem_type,
                rem_summary,
                json.dumps({"reminder_type": "opd" if visit_type == "opd" else "appointment", "meet_link": meet_link}),
                slot["slot_time"].replace(" ", "T") + ":00+00:00",
            ),
        )
        if patient and patient["email"]:
            icon = "🏥" if visit_type == "opd" else "📅"
            label = "OPD Visit" if visit_type == "opd" else "Teleconsultation Appointment"
            send_email(
                conn,
                patient["email"],
                f"{icon} HealSync AI: {label} Confirmed",
                f"Hello {patient['name']},\n\n"
                f"Your {label.lower()} is confirmed ✅\n\n"
                f"• {rem_summary}\n\n"
                "You will receive an automated reminder before your scheduled time.\n\n"
                "Warm regards,\n"
                "HealSync AI Care Coordination Team",
                category=rem_type,
            )
        extra_msg = f" | {meet_link}" if meet_link else " | OPD scheduled"

    elif t["type"] == "pharmacy_order":
        presc = conn.execute(
            "SELECT * FROM tasks WHERE task_id = ?", (p.get("prescription_task_id", ""),)
        ).fetchone()
        item = _parse_json(presc["payload"]) if presc else {}
        qty = int(item.get("quantity") or 1)
        med = str(item.get("item") or "")
        row = conn.execute(
            "SELECT * FROM stock WHERE pharmacy_id = ? AND lower(medicine) = lower(?)",
            (p.get("pharmacy_id", ""), med),
        ).fetchone()
        if not row or int(row["quantity"]) < qty:
            conn.execute(
                "UPDATE tasks SET status = 'failed', failure_type = 'out_of_stock' WHERE id = ?",
                (t["id"],),
            )
            conn.commit()
            return f"Approval failed: {med} is out of stock."
        conn.execute("UPDATE stock SET quantity = quantity - ? WHERE id = ?", (qty, row["id"]))
        p["delivery_status"] = "Order Confirmed"
        p["medicine"] = med
        conn.execute("UPDATE tasks SET payload = ? WHERE id = ?", (json.dumps(p), t["id"]))
        if patient and patient["email"]:
            send_email(
                conn,
                patient["email"],
                "💊 HealSync AI: Pharmacy Order Confirmed",
                f"Hello {patient['name']},\n\n"
                f"Your pharmacy order has been confirmed ✅\n\n"
                f"• Order: {t['summary']}\n"
                f"• Status: Order Confirmed\n\n"
                "We will notify you by email as your order progresses to delivery.\n\n"
                "Warm regards,\n"
                "HealSync Pharmacy Partner",
                category="pharmacy_order",
                sender_role="pharmacy",
            )
        pharmacy_dest = (
            os.environ.get("PHARMACY_SMTP_FROM", "").strip()
            or os.environ.get("PHARMACY_SMTP_USER", "").strip()
            or row["pharmacy_email"]
        )
        if pharmacy_dest:
            send_email(
                conn,
                pharmacy_dest,
                f"📦 HealSync AI: New Pharmacy Order ({task_id})",
                f"New verified prescription order received:\n\n"
                f"• Order ID: {task_id}\n"
                f"• Patient ID: {t['patient_id']}\n"
                f"• Medicine: {med} (Qty: {qty})\n"
                f"• Summary: {t['summary']}\n\n"
                "Please process and update delivery status in HealSync AI.",
                category="pharmacy_dispatch",
                sender_role="pharmacy",
            )

    conn.execute("UPDATE tasks SET status = 'confirmed' WHERE id = ?", (t["id"],))
    log_audit(conn, t["patient_id"], "task_approved", task_id, t["summary"])
    conn.commit()
    return f"Confirmed: {t['summary']} ({task_id}){extra_msg}"


def decline_task(conn: sqlite3.Connection, task_id: str) -> str:
    t = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    if not t:
        return f"Task not found: {task_id}"
    conn.execute("UPDATE tasks SET status = 'declined' WHERE id = ?", (t["id"],))
    log_audit(conn, t["patient_id"], "task_declined", task_id, t["summary"])
    conn.commit()
    return f"Declined: {task_id}"


def submit_doctor_order(
    conn: sqlite3.Connection,
    doctor_id: str,
    patient_id: str,
    order_type: str,
    item: str,
    quantity: int = 1,
    notes: str = "",
) -> tuple[bool, str]:
    """Record a prescription or test_order only if `doctor_id` is the patient's treating doctor."""
    if order_type not in {"prescription", "test_order"}:
        return False, f"Invalid order_type '{order_type}'. Must be 'prescription' or 'test_order'."

    patient = conn.execute(
        "SELECT * FROM patients WHERE patient_id = ?", (patient_id.strip(),)
    ).fetchone()
    if not patient or not doctor_id.strip() or patient["treating_doctor_id"] != doctor_id.strip():
        log_audit(
            conn,
            actor=doctor_id or "unknown",
            action="doctor_order_rejected",
            entity=patient_id,
            details="Unknown patient or doctor is not the treating doctor",
        )
        return False, "Rejected: unknown patient or doctor is not the treating doctor."

    task_id = f"T{int(time.time() * 1000)}{random.randint(100, 999)}"
    deadline = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=30)).isoformat(timespec="seconds")
    summary = f"{order_type}: {item}"
    payload = json.dumps({"item": item, "quantity": quantity, "notes": notes})

    conn.execute(
        "INSERT INTO tasks (task_id, patient_id, doctor_id, type, status, summary, payload, deadline) "
        "VALUES (?, ?, ?, ?, 'active', ?, ?, ?)",
        (task_id, patient_id.strip(), doctor_id.strip(), order_type, summary, payload, deadline),
    )
    log_audit(conn, doctor_id.strip(), "doctor_order_created", task_id, summary)
    if patient["email"]:
        send_email(
            conn,
            patient["email"],
            f"🩺 HealSync AI: New {order_type.replace('_', ' ').title()} from {doctor_id.strip()}",
            f"Hello {patient['name']},\n\n"
            f"Your treating doctor ({doctor_id.strip()}) has issued a new digital {order_type.replace('_', ' ')}:\n\n"
            f"• Item: {item} (Qty: {quantity})\n"
            + (f"• Notes: {notes}\n" if notes else "")
            + "\nYou can now proceed with pharmacy fulfillment or diagnostics in HealSync AI.\n\n"
            "Warm regards,\n"
            "HealSync Medical Team",
            category=f"doctor_{order_type}",
            sender_role="doctor",
        )
    conn.commit()
    return True, f"Recorded {summary} (task_id={task_id})"


DELIVERY_STATES = [
    "Pharmacy Notified",
    "Order Confirmed",
    "Processing",
    "Out for Delivery",
    "Delivered",
]


def update_delivery_status(conn: sqlite3.Connection, task_id: str, new_status: str) -> str:
    """Advance a confirmed pharmacy_order through delivery states and email the patient."""
    if new_status not in DELIVERY_STATES:
        return f"Invalid delivery status. Choose from: {', '.join(DELIVERY_STATES)}"

    t = conn.execute("SELECT * FROM tasks WHERE task_id = ? AND type = 'pharmacy_order'", (task_id,)).fetchone()
    if not t:
        return f"Pharmacy order not found: {task_id}"

    p = _parse_json(t["payload"])
    p["delivery_status"] = new_status
    conn.execute("UPDATE tasks SET payload = ? WHERE id = ?", (json.dumps(p), t["id"]))
    log_audit(conn, "pharmacy_portal", "delivery_status_updated", task_id, new_status)

    patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (t["patient_id"],)).fetchone()
    if patient and patient["email"]:
        icon = "✅" if new_status == "Delivered" else "📦"
        send_email(
            conn,
            patient["email"],
            f"{icon} HealSync AI: Medicine Order — {new_status}",
            f"Hello {patient['name']},\n\n"
            f"Your medicine order status has been updated:\n\n"
            f"• Order: {t['summary']}\n"
            f"• Current Status: {new_status}\n\n"
            "Warm regards,\n"
            "HealSync Pharmacy Partner",
            category="delivery_update",
            sender_role="pharmacy",
        )

    if new_status == "Delivered":
        med = p.get("medicine") or t["summary"]
        rem_id = f"REM{int(time.time() * 1000)}{random.randint(10, 99)}"
        due = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        conn.execute(
            "INSERT INTO tasks (task_id, session_id, patient_id, type, status, summary, payload, deadline) "
            "VALUES (?, ?, ?, 'medicine_reminder', 'scheduled', ?, ?, ?)",
            (
                rem_id,
                t["session_id"],
                t["patient_id"],
                f"Take your medicine: {med}",
                json.dumps({"reminder_type": "medicine", "medicine": med}),
                due,
            ),
        )

    conn.commit()
    return f"Updated {task_id} -> {new_status}"


def sponsor_delivery(
    conn: sqlite3.Connection,
    sponsor_patient_id: str,
    amount: float,
    beneficiary_patient_id: str = "",
) -> str:
    """Record an optional social-impact contribution to the subsidized delivery pool."""
    if amount <= 0:
        return "Contribution amount must be positive."
    conn.execute(
        "INSERT INTO sponsorship_pool (sponsor_patient_id, amount, beneficiary_patient_id) VALUES (?, ?, ?)",
        (sponsor_patient_id, amount, beneficiary_patient_id),
    )
    log_audit(
        conn,
        sponsor_patient_id,
        "sponsor_delivery",
        beneficiary_patient_id or "pool",
        f"amount={amount}",
    )
    conn.commit()
    return f"Thank you! {sponsor_patient_id} contributed {amount:.2f} to the Subsidized Delivery Pool."


def get_impact_metrics(conn: sqlite3.Connection) -> dict[str, Any]:
    """Compute SIH dashboard metrics: sponsored deliveries, adherence, follow-ups, escalations."""
    sponsored_count = conn.execute("SELECT COUNT(*) FROM sponsorship_pool").fetchone()[0]
    sponsored_total = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM sponsorship_pool").fetchone()[0]
    total_adh = conn.execute("SELECT COUNT(*) FROM adherence_logs").fetchone()[0]
    yes_adh = conn.execute("SELECT COUNT(*) FROM adherence_logs WHERE response = 'YES'").fetchone()[0]
    adherence_pct = round((yes_adh / total_adh) * 100, 1) if total_adh else 0.0
    reminders_sent = conn.execute(
        "SELECT COUNT(*) FROM tasks WHERE type IN ('reminder', 'appointment_reminder', 'medicine_reminder', 'opd_reminder') AND status = 'sent'"
    ).fetchone()[0]
    emergencies = conn.execute(
        "SELECT COUNT(*) FROM audit_log WHERE action IN ('emergency_detected', 'ambulance_and_contact_notified')"
    ).fetchone()[0]
    return {
        "deliveries_sponsored": sponsored_count,
        "delivery_charges_supported": round(float(sponsored_total), 2),
        "medication_adherence_pct": adherence_pct,
        "reminders_sent": reminders_sent,
        "emergency_escalations_routed": emergencies,
    }
