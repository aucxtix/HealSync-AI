"""Policy-enforced SMTP notification dispatcher for HealSync AI."""

from __future__ import annotations

import datetime as dt
import json
import mimetypes
import os
import smtplib
import sqlite3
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
    conversation_id: str = "",
    references: str = "",
    workflow_id: str = "",
    request_version: str = "",
    idempotency_key: str | None = None,
    defer_delivery: bool = False,
    html_body: str = "",
) -> str:
    """Persist the real wire identifiers before delivery; repeated keys never send twice."""
    from .email_conversations import init_conversation_schema, create_conversation
    init_conversation_schema(conn)
    if idempotency_key:
        existing = conn.execute("SELECT delivery_status FROM email_outbox WHERE idempotency_key=?", (idempotency_key,)).fetchone()
        if existing:
            return existing[0]
    clean_recipient = sanitize_header(recipient).lower()
    smtp_user, smtp_pass, smtp_from, reply_to = _resolve_smtp_credentials(sender_role)
    status = "queued"
    if enforce_policy:
        decision = authorize_email_send(conn, sender_role, clean_recipient, policy_context)
        if not decision.allowed:
            status = f"blocked: {decision.reason}"
    # Serialize idempotency-key insertion across workers after the policy check.
    conn.commit()
    conn.execute('BEGIN IMMEDIATE')
    if idempotency_key:
        existing = conn.execute("SELECT delivery_status FROM email_outbox WHERE idempotency_key=?", (idempotency_key,)).fetchone()
        if existing:
            conn.rollback()
            return existing[0]
    if not conversation_id:
        conversation_id = create_conversation(conn, clean_recipient, category, workflow_id, request_version)
    thread = conn.execute("SELECT recipient FROM email_conversations WHERE conversation_id=?", (conversation_id,)).fetchone()
    if not thread or thread[0] != clean_recipient.lower():
        conn.rollback()
        raise ValueError("Conversation recipient mismatch")
    message_id = make_msgid(domain="healsync.ai")
    clean_subject = sanitize_header(subject)
    if conversation_id not in clean_subject:
        clean_subject += f" [{conversation_id}]"
    refs = sanitize_header(references or in_reply_to)[-8000:]
    parent = sanitize_header(in_reply_to)
    cur = conn.execute(
        "INSERT INTO email_outbox (sender_role,sender_email,recipient,subject,body,html_body,category,delivery_status,"
        "message_id,conversation_id,in_reply_to,references_header,idempotency_key,attachments_json,policy_context_json,enforce_policy) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (sender_role, smtp_from, clean_recipient, clean_subject, body, html_body, category, status, message_id,
         conversation_id, parent, refs, idempotency_key, json.dumps(attachments or []), json.dumps(policy_context or {}), int(enforce_policy)),
    )
    conn.execute(
        "INSERT INTO email_messages (conversation_id,direction,message_id,in_reply_to,references_header,sender,recipient,subject,body,status,outbox_id) "
        "VALUES (?,'outbound',?,?,?,?,?,?,?,?,?)",
        (conversation_id,message_id,parent,refs,smtp_from,clean_recipient,clean_subject,body,status,cur.lastrowid),
    )
    conn.commit()
    if status != "queued" or defer_delivery:
        return status
    return deliver_outbox(conn, cur.lastrowid)


def deliver_outbox(conn: sqlite3.Connection, outbox_id: int) -> str:
    """Claim once. SMTP's uncertain-delivery window requires manual reconciliation."""
    row = conn.execute("SELECT * FROM email_outbox WHERE id=?", (outbox_id,)).fetchone()
    if not row:
        raise ValueError("Outbox message missing")
    if row['delivery_status'] not in {'queued', 'retry_pending'}:
        return row['delivery_status']
    smtp_host = os.environ.get("SMTP_HOST", "").strip()
    if not smtp_host:
        status = 'logged_local'
    else:
        decision = authorize_email_send(conn, row['sender_role'], row['recipient'], json.loads(row['policy_context_json']))
        if row['enforce_policy'] and not decision.allowed:
            status = 'blocked: ' + decision.reason
        else:
            claimed = conn.execute(
                "UPDATE email_outbox SET delivery_status='sending',attempts=attempts+1 WHERE id=? AND delivery_status IN ('queued','retry_pending')",
                (outbox_id,),
            ).rowcount
            conn.commit()
            if not claimed:
                return 'sending'
            user, password, sender, _ = _resolve_smtp_credentials(row['sender_role'])
            msg = EmailMessage()
            msg['From'] = _format_sender_header(row['sender_role'], sender)
            msg['To'] = row['recipient']
            msg['Subject'] = row['subject']
            msg['Message-ID'] = row['message_id']
            # All replies land in the mailbox actually polled by our receiver.
            reply_to = os.environ.get('EMAIL_REPLY_TO') or os.environ.get('IMAP_USER') or os.environ.get('SMTP_USER') or sender
            msg['Reply-To'] = sanitize_header(reply_to)
            if row['in_reply_to']:
                msg['In-Reply-To'] = row['in_reply_to']
                msg['References'] = row['references_header']
                msg['Auto-Submitted'] = 'auto-replied'
            else:
                msg['Auto-Submitted'] = 'auto-generated'
            msg.set_content(row['body'])
            if 'html_body' in row.keys() and row['html_body']:
                msg.add_alternative(row['html_body'], subtype='html')
            _attach_files(msg, json.loads(row['attachments_json']))
            routes = [(user, password, sender)]
            sys_user, sys_pass, sys_from, _ = _resolve_smtp_credentials('system')
            if row['sender_role'] != 'system' and sys_user and sys_pass and sys_user != user:
                routes.append((sys_user, sys_pass, sys_from))
            for route_index, (route_user, route_pass, route_from) in enumerate(routes):
                sending_data = False
                try:
                    import ssl
                    msg.replace_header('From', _format_sender_header(row['sender_role'], route_from))
                    with smtplib.SMTP(smtp_host, int(os.environ.get('SMTP_PORT', '587')), timeout=15) as server:
                        server.starttls(context=ssl.create_default_context())
                        if route_user and route_pass:
                            server.login(route_user, route_pass)
                        sending_data = True
                        refused = server.send_message(msg)
                        if refused:
                            raise smtplib.SMTPRecipientsRefused(refused)
                    status = 'sent_smtp_fallback' if route_index else 'sent_smtp'
                    conn.execute('UPDATE email_outbox SET sender_email=? WHERE id=?', (route_from, outbox_id))
                    conn.execute('UPDATE email_messages SET sender=? WHERE outbox_id=?', (route_from, outbox_id))
                    break
                except (OSError, smtplib.SMTPException):
                    # Fallback only before DATA; never resend uncertain delivery.
                    status = 'delivery_uncertain' if sending_data else ('retry_pending' if row['attempts'] < 4 else 'failed')
                    if sending_data:
                        break
    conn.execute("UPDATE email_outbox SET delivery_status=?, next_attempt_at=datetime('now','+5 minutes') WHERE id=?", (status,outbox_id))
    conn.execute("UPDATE email_messages SET status=? WHERE outbox_id=?", (status,outbox_id))
    log_audit(conn, 'email_dispatcher', 'email_delivery_result', str(outbox_id), f'status={status}')
    if status.startswith('sent_smtp') and row['idempotency_key'] and row['idempotency_key'].startswith('reminder:'):
        conn.execute("UPDATE tasks SET status='sent' WHERE task_id=? AND status='email_queued'", (row['idempotency_key'][len('reminder:'):],))
    conn.commit()
    return status


def retry_pending_emails(conn: sqlite3.Connection) -> list[str]:
    from .email_conversations import init_conversation_schema
    init_conversation_schema(conn)
    rows = conn.execute("SELECT id FROM email_outbox WHERE delivery_status IN ('queued','retry_pending') AND next_attempt_at<=datetime('now') LIMIT 50").fetchall()
    return [deliver_outbox(conn, row[0]) for row in rows]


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
            workflow_id=r["task_id"],
            idempotency_key=f"reminder:{r['task_id']}",
        )

        conn.execute("UPDATE tasks SET status = ? WHERE id = ?", ("sent" if delivery_status.startswith("sent_smtp") else "email_queued", r["id"]))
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
