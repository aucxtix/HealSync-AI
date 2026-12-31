"""Email notification and scheduled reminder dispatcher for system, doctor, and pharmacy roles."""

from __future__ import annotations

import datetime as dt
import json
import mimetypes
import os
import smtplib
import sqlite3
from email.message import EmailMessage
from pathlib import Path
from typing import Any

from .db import log_audit

ROLE_DEFAULTS = {
    "system": ("SMTP_USER", "SMTP_PASS", "SMTP_FROM", "mediconnect.system.agent@gmail.com"),
    "doctor": ("DOCTOR_SMTP_USER", "DOCTOR_SMTP_PASS", "DOCTOR_SMTP_FROM", "mediconnect.doctor7@gmail.com"),
    "pharmacy": ("PHARMACY_SMTP_USER", "PHARMACY_SMTP_PASS", "PHARMACY_SMTP_FROM", "mediconnect.pharma07@gmail.com"),
    "lab": ("LAB_SMTP_USER", "LAB_SMTP_PASS", "LAB_SMTP_FROM", "mediconnect.lab@gmail.com"),
    "patient": ("PATIENT_SMTP_USER", "PATIENT_SMTP_PASS", "PATIENT_SMTP_FROM", "furatixxx@gmail.com"),
}


def _resolve_smtp_credentials(sender_role: str) -> tuple[str, str, str, str]:
    """Return (smtp_user, smtp_pass, smtp_from, reply_to) for the given sender_role."""
    sys_user = os.environ.get("SMTP_USER", "").strip()
    sys_pass = os.environ.get("SMTP_PASS", "").strip()
    sys_from = os.environ.get("SMTP_FROM", sys_user or "mediconnect.system.agent@gmail.com").strip()

    if sender_role not in ROLE_DEFAULTS or sender_role == "system":
        return sys_user, sys_pass, sys_from, sys_from

    u_key, p_key, f_key, default_addr = ROLE_DEFAULTS[sender_role]
    role_user = os.environ.get(u_key, "").strip()
    role_pass = os.environ.get(p_key, "").strip()
    role_from = os.environ.get(f_key, role_user or default_addr).strip()

    if role_user and role_pass:
        return role_user, role_pass.replace(" ", ""), role_from, role_from
    # Fall back to system SMTP relay while preserving the role's Reply-To address
    return sys_user, sys_pass.replace(" ", ""), sys_from, role_from


def _attach_files(msg: EmailMessage, attachments: list[str] | None) -> None:
    for file_path in attachments or []:
        p = Path(file_path)
        if not p.is_file():
            continue
        ctype, _ = mimetypes.guess_type(str(p))
        maintype, subtype = (ctype.split("/", 1) if ctype and "/" in ctype else ("application", "octet-stream"))
        msg.add_attachment(p.read_bytes(), maintype=maintype, subtype=subtype, filename=p.name)


def send_email(
    conn: sqlite3.Connection,
    recipient: str,
    subject: str,
    body: str,
    category: str = "general",
    sender_role: str = "system",
    in_reply_to: str = "",
    attachments: list[str] | None = None,
) -> str:
    """Send an email via SMTP if configured, and always record it in `email_outbox`."""
    smtp_host = os.environ.get("SMTP_HOST", "").strip()
    smtp_port = int(os.environ.get("SMTP_PORT", "587"))
    smtp_user, smtp_pass, smtp_from, reply_to = _resolve_smtp_credentials(sender_role)

    status = "logged_local"
    if smtp_host and recipient:
        msg = EmailMessage()
        msg["From"] = smtp_from
        msg["To"] = recipient
        msg["Subject"] = subject
        if reply_to and reply_to != smtp_from:
            msg["Reply-To"] = reply_to
        if in_reply_to:
            msg["In-Reply-To"] = in_reply_to
            msg["References"] = in_reply_to
        msg.set_content(body)
        _attach_files(msg, attachments)
        try:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                server.starttls()
                if smtp_user and smtp_pass:
                    server.login(smtp_user, smtp_pass)
                server.send_message(msg)
            status = "sent_smtp"
        except Exception as exc:
            if sender_role != "system":
                sys_user, sys_pass, sys_from, _ = _resolve_smtp_credentials("system")
                if sys_user and sys_pass and sys_user != smtp_user:
                    try:
                        fallback_msg = EmailMessage()
                        fallback_msg["From"] = sys_from
                        fallback_msg["To"] = recipient
                        fallback_msg["Subject"] = subject
                        if reply_to:
                            fallback_msg["Reply-To"] = reply_to
                        if in_reply_to:
                            fallback_msg["In-Reply-To"] = in_reply_to
                            fallback_msg["References"] = in_reply_to
                        fallback_msg.set_content(body)
                        _attach_files(fallback_msg, attachments)
                        with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                            server.starttls()
                            server.login(sys_user, sys_pass)
                            server.send_message(fallback_msg)
                        status = "sent_smtp_fallback"
                    except Exception as fb_exc:
                        status = f"smtp_error: {exc} | fallback_error: {fb_exc}"
                else:
                    status = f"smtp_error: {exc}"
            else:
                status = f"smtp_error: {exc}"

    conn.execute(
        "INSERT INTO email_outbox (sender_role, sender_email, recipient, subject, body, category, delivery_status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (sender_role, reply_to or smtp_from, recipient, subject, body, category, status),
    )
    conn.commit()
    return status


def _parse_due(deadline: str) -> dt.datetime | None:
    if not deadline:
        return None
    try:
        parsed = dt.datetime.fromisoformat(deadline.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed
    except ValueError:
        return None


def send_due_reminders(
    conn: sqlite3.Connection,
    now: dt.datetime | None = None,
) -> list[dict[str, Any]]:
    """Find scheduled appointment, medicine, and OPD reminders that are due and email them."""
    current = now or dt.datetime.now(dt.timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=dt.timezone.utc)

    rows = conn.execute(
        "SELECT * FROM tasks WHERE type IN ('reminder', 'appointment_reminder', 'medicine_reminder', 'opd_reminder') "
        "AND status = 'scheduled' ORDER BY id"
    ).fetchall()

    sent: list[dict[str, Any]] = []
    for r in rows:
        due = _parse_due(r["deadline"])
        if due is None or due > current:
            continue

        patient = conn.execute(
            "SELECT * FROM patients WHERE patient_id = ?", (r["patient_id"],)
        ).fetchone()
        if not patient or not patient["email"]:
            continue

        payload = {}
        try:
            payload = json.loads(r["payload"] or "{}")
        except Exception:
            pass
        kind = payload.get("reminder_type") or r["type"].replace("_reminder", "")
        if kind == "reminder":
            kind = "followup"

        subject_map = {
            "appointment": "📅 HealSync AI: Upcoming Appointment Reminder",
            "medicine": "💊 HealSync AI: Medicine Dose Reminder",
            "opd": "🏥 HealSync AI: OPD Visit Reminder",
        }
        subject = subject_map.get(kind, "🔔 HealSync AI: Care Reminder")
        body = (
            f"Hello {patient['name']},\n\n"
            f"This is a friendly {kind.upper()} reminder from HealSync AI:\n\n"
            f"• Details: {r['summary']}\n"
            f"• Scheduled Time: {r['deadline']}\n\n"
            "If this is a medicine reminder, please reply YES or NO to stay on track with your care plan.\n\n"
            "Warm regards,\n"
            "HealSync AI Care Coordination Team\n"
        )
        delivery_status = send_email(
            conn,
            patient["email"],
            subject,
            body,
            category=f"{kind}_reminder",
            sender_role="system",
        )

        conn.execute("UPDATE tasks SET status = 'sent' WHERE id = ?", (r["id"],))
        log_audit(
            conn,
            "reminder_service",
            f"email_reminder_sent:{kind}",
            r["task_id"],
            f"to={patient['email']} status={delivery_status}",
        )
        sent.append(
            {
                "task_id": r["task_id"],
                "patient_id": r["patient_id"],
                "kind": kind,
                "recipient": patient["email"],
                "delivery_status": delivery_status,
            }
        )

    conn.commit()
    return sent
