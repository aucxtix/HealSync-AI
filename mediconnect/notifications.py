"""Policy-enforced SMTP notification dispatcher for HealSync AI."""

from __future__ import annotations

import datetime as dt
import json
import mimetypes
import os
import smtplib
import sqlite3
import time
import uuid
from email.message import EmailMessage
from email.utils import make_msgid
from pathlib import Path
from typing import Any

from .db import log_audit
from .email_policy import authorize_email_send, sanitize_header

ROLE_DEFAULTS = {
    "system": ("SMTP_USER", "SMTP_PASS", "SMTP_FROM", "mediconnect.system.agent@gmail.com"),
    "admin": ("ADMIN_SMTP_USER", "ADMIN_SMTP_PASS", "ADMIN_SMTP_FROM", "mediconnect.system.agent@gmail.com"),
    "doctor": ("DOCTOR_SMTP_USER", "DOCTOR_SMTP_PASS", "DOCTOR_SMTP_FROM", "mediconnect.doctor7@gmail.com"),
    "pharmacy": ("PHARMACY_SMTP_USER", "PHARMACY_SMTP_PASS", "PHARMACY_SMTP_FROM", "mediconnect.pharma07@gmail.com"),
    # Lab technician emails intentionally use mediconnect.system.agent@gmail.com until instructed
    "lab": ("LAB_SMTP_USER", "LAB_SMTP_PASS", "LAB_SMTP_FROM", "mediconnect.system.agent@gmail.com"),
    "patient": ("PATIENT_SMTP_USER", "PATIENT_SMTP_PASS", "PATIENT_SMTP_FROM", "furatixxx@gmail.com"),
}


def _resolve_smtp_credentials(sender_role: str) -> tuple[str, str, str, str]:
    """Return (smtp_user, smtp_pass, smtp_from, reply_to) for the given sender_role."""
    sys_user = os.environ.get("SMTP_USER", "").strip()
    sys_pass = os.environ.get("SMTP_PASS", "").replace(" ", "").strip()
    sys_from = os.environ.get("SMTP_FROM", sys_user or "mediconnect.system.agent@gmail.com").strip()

    if sender_role == "lab" and os.environ.get("LAB_USE_DIRECT_SMTP", "").lower() != "true":
        return sys_user, sys_pass, sys_from, sys_from

    if sender_role not in ROLE_DEFAULTS or sender_role in {"system", "admin"}:
        return sys_user, sys_pass, sys_from, sys_from

    u_key, p_key, f_key, default_addr = ROLE_DEFAULTS[sender_role]
    role_user = os.environ.get(u_key, "").strip()
    role_pass = os.environ.get(p_key, "").replace(" ", "").strip()
    role_from = os.environ.get(f_key, role_user or default_addr).strip()

    if role_user and role_pass:
        return role_user, role_pass, role_from, role_from
    return sys_user, sys_pass, sys_from, role_from


ROLE_DISPLAY_NAMES = {
    "system": "System Support | HealSync AI",
    "admin": "Admin Desk | HealSync AI",
    "doctor": "Doctor | HealSync AI",
    "pharmacy": "Pharmacy | HealSync AI",
    "lab": "Diagnostics Lab | HealSync AI",
    "patient": "Patient | HealSync AI",
}


def _format_sender_header(sender_role: str, addr: str) -> str:
    clean = sanitize_header(addr)
    display = ROLE_DISPLAY_NAMES.get(sender_role, "HealSync AI")
    return f"{display} <{clean}>" if clean else display


def _attach_files(msg: EmailMessage, attachments: list[str] | None) -> None:
    for file_path in attachments or []:
        p = Path(file_path)
        if not p.is_file():
            continue
        if p.stat().st_size > 15 * 1024 * 1024:
            continue
        ctype, _ = mimetypes.guess_type(str(p))
        maintype, subtype = (ctype.split("/", 1) if ctype and "/" in ctype else ("application", "octet-stream"))
        msg.add_attachment(p.read_bytes(), maintype=maintype, subtype=subtype, filename=p.name)


def _ensure_outbox_columns(conn: sqlite3.Connection) -> None:
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(email_outbox)").fetchall()}
    if "sender_role" not in cols:
        conn.execute("ALTER TABLE email_outbox ADD COLUMN sender_role TEXT NOT NULL DEFAULT 'system'")
    if "sender_email" not in cols:
        conn.execute("ALTER TABLE email_outbox ADD COLUMN sender_email TEXT NOT NULL DEFAULT ''")


def send_email(
    conn: sqlite3.Connection,
    recipient: str,
    subject: str,
    body: str,
    category: str = "general",
    sender_role: str = "system",
    in_reply_to: str = "",
    attachments: list[str] | None = None,
    policy_context: dict[str, Any] | None = None,
    enforce_policy: bool = True,
) -> str:
    """Authorize through centralized policy, sanitize headers, send via SMTP with retry, and log."""
    _ensure_outbox_columns(conn)
    clean_recipient = sanitize_header(recipient)
    clean_subject = sanitize_header(subject)
    clean_reply_to_hdr = sanitize_header(in_reply_to)
    smtp_user, smtp_pass, smtp_from, reply_to = _resolve_smtp_credentials(sender_role)

    if enforce_policy:
        decision = authorize_email_send(conn, sender_role, clean_recipient, policy_context)
        if not decision.allowed:
            status = f"blocked: {decision.reason}"
            conn.execute(
                "INSERT INTO email_outbox (sender_role, sender_email, recipient, subject, body, category, delivery_status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (sender_role, reply_to or smtp_from, clean_recipient, clean_subject, body, category, status),
            )
            conn.commit()
            return status

    smtp_host = os.environ.get("SMTP_HOST", "").strip()
    smtp_port = int(os.environ.get("SMTP_PORT", "587"))
    status = "logged_local"

    if smtp_host and clean_recipient:
        msg = EmailMessage()
        msg["From"] = _format_sender_header(sender_role, smtp_from)
        msg["To"] = clean_recipient
        msg["Message-ID"] = make_msgid(domain="healsync.ai")
        if clean_reply_to_hdr:
            # Legitimate reply: keep original subject & thread headers
            msg["Subject"] = clean_subject
            msg["In-Reply-To"] = clean_reply_to_hdr
            msg["References"] = clean_reply_to_hdr
        else:
            # Independent notification: unique ref tag prevents Gmail threading
            uniq_tag = f"[HS-{uuid.uuid4().hex[:5].upper()}]"
            msg["Subject"] = clean_subject if "[HS-" in clean_subject else f"{clean_subject} {uniq_tag}"
            msg["X-Entity-Ref-ID"] = uuid.uuid4().hex
        if reply_to and reply_to != smtp_from:
            msg["Reply-To"] = sanitize_header(reply_to)
        msg.set_content(body)
        _attach_files(msg, attachments)

        last_exc: Exception | None = None
        for attempt in range(2):
            try:
                with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                    server.starttls()
                    if smtp_user and smtp_pass:
                        server.login(smtp_user, smtp_pass)
                    server.send_message(msg)
                status = "sent_smtp"
                last_exc = None
                break
            except Exception as exc:
                last_exc = exc
                if attempt == 0:
                    time.sleep(0.5)

        if last_exc is not None:
            if sender_role != "system":
                sys_user, sys_pass, sys_from, _ = _resolve_smtp_credentials("system")
                if sys_user and sys_pass and sys_user != smtp_user:
                    try:
                        fb = EmailMessage()
                        fb["From"] = _format_sender_header(sender_role, sys_from)
                        fb["To"] = clean_recipient
                        fb["Message-ID"] = make_msgid(domain="healsync.ai")
                        fb["Subject"] = msg["Subject"]
                        if reply_to:
                            fb["Reply-To"] = sanitize_header(reply_to)
                        if clean_reply_to_hdr:
                            fb["In-Reply-To"] = clean_reply_to_hdr
                            fb["References"] = clean_reply_to_hdr
                        else:
                            fb["X-Entity-Ref-ID"] = uuid.uuid4().hex
                        fb.set_content(body)
                        _attach_files(fb, attachments)
                        with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
                            server.starttls()
                            server.login(sys_user, sys_pass)
                            server.send_message(fb)
                        status = "sent_smtp_fallback"
                    except Exception as fb_exc:
                        status = f"smtp_error: {last_exc} | fallback_error: {fb_exc}"
                else:
                    status = f"smtp_error: {last_exc}"
            else:
                status = f"smtp_error: {last_exc}"

    conn.execute(
        "INSERT INTO email_outbox (sender_role, sender_email, recipient, subject, body, category, delivery_status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (sender_role, reply_to or smtp_from, clean_recipient, clean_subject, body, category, status),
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

        patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (r["patient_id"],)).fetchone()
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
        log_audit(conn, "reminder_service", f"email_reminder_sent:{kind}", r["task_id"], f"to={patient['email']} status={delivery_status}")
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
