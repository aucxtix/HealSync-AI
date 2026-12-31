"""Policy-enforced inbound email polling, smart routing, auto-acknowledgement, and threaded replies."""

from __future__ import annotations

import datetime as dt
import email
import hashlib
import imaplib
import os
import sqlite3
from email.header import decode_header
from email.utils import parseaddr
from typing import Any

from .agents import build_medi_connect_agent
from .db import log_audit
from .email_policy import init_email_governance_schema, sanitize_header
from .email_router import classify_and_route_email
from .email_templates import render_template
from .llm import LocalLLMClient
from .notifications import send_email
from .rules import check_emergency, format_outcomes_reply, validate_proposals


def _decode_mime(value: str | None) -> str:
    if not value:
        return ""
    parts = []
    for chunk, charset in decode_header(value):
        if isinstance(chunk, bytes):
            parts.append(chunk.decode(charset or "utf-8", errors="replace"))
        else:
            parts.append(chunk)
    return "".join(parts)


def _extract_body(msg: email.message.Message) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and "attachment" not in str(
                part.get("Content-Disposition") or ""
            ):
                payload = part.get_payload(decode=True)
                if payload is not None:
                    return payload.decode(part.get_content_charset() or "utf-8", errors="replace").strip()
        return ""
    payload = msg.get_payload(decode=True)
    if payload is None:
        return ""
    return payload.decode(msg.get_content_charset() or "utf-8", errors="replace").strip()


def process_inbound_email(
    conn: sqlite3.Connection,
    llm: LocalLLMClient,
    sender_email: str,
    subject: str,
    body: str,
    message_id: str = "",
    send_ack: bool = False,
) -> dict[str, Any]:
    """Process one inbound email with deduplication, smart single-agent routing, and policy-checked reply."""
    init_email_governance_schema(conn)
    clean_sender = sanitize_header(sender_email).lower()
    clean_subject = sanitize_header(subject)
    dedupe_msg_id = sanitize_header(message_id) or hashlib.sha256(
        f"{clean_sender}:{clean_subject}:{body[:200]}".encode("utf-8")
    ).hexdigest()

    # Duplicate / loop prevention via email_inbound_log
    dup = conn.execute("SELECT ref_id, status FROM email_inbound_log WHERE message_id = ?", (dedupe_msg_id,)).fetchone()
    if dup and message_id:
        return {
            "sender": clean_sender,
            "skipped": True,
            "reason": "duplicate_message_id",
            "ref_id": dup["ref_id"],
        }

    patient = conn.execute("SELECT * FROM patients WHERE lower(email) = ?", (clean_sender,)).fetchone()
    patient_id = patient["patient_id"] if patient else ""
    session_id = f"email_{clean_sender}"
    combined = f"Subject: {clean_subject}\n{body}".strip()

    routing = classify_and_route_email(conn, clean_subject, body)
    ref_id = routing["ref_id"]

    conn.execute(
        "INSERT OR IGNORE INTO email_inbound_log "
        "(message_id, thread_id, sender_email, sender_role, subject, routed_role, routed_mailbox, routing_reason, ref_id, status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'processing')",
        (
            dedupe_msg_id,
            dedupe_msg_id,
            clean_sender,
            "patient" if patient else "external",
            clean_subject,
            routing["routed_role"],
            routing["routed_address"],
            routing["reason"],
            ref_id,
        ),
    )
    conn.commit()

    reply_subject = clean_subject if clean_subject.lower().startswith("re:") else f"Re: {clean_subject or 'HealSync AI'}"
    emergency = check_emergency(conn, session_id, combined, patient_id=patient_id)

    if send_ack and not emergency:
        ack_subj, ack_body = render_template(
            conn,
            "auto_acknowledgement",
            {
                "subject": clean_subject or "HealSync AI",
                "name": patient["name"] if patient else "there",
                "team": routing["display_name"],
                "ref_id": ref_id,
            },
        )
        send_email(
            conn,
            recipient=clean_sender,
            subject=ack_subj,
            body=ack_body,
            category="acknowledgement",
            sender_role=routing["routed_role"],
            in_reply_to=message_id,
        )
        conn.execute("UPDATE email_inbound_log SET ack_sent = 1 WHERE message_id = ?", (dedupe_msg_id,))
        conn.commit()

    if emergency:
        reply_text = emergency
        sender_role = "system"
        category = "emergency_auto_reply"
    else:
        sender_role = routing["routed_role"]
        category = "pharmacy_order_reply" if sender_role == "pharmacy" else "email_auto_reply"
        master = build_medi_connect_agent(conn, llm)
        prompt = (
            f"Session ID: {session_id}\n"
            f"Reference ID: {ref_id}\n"
            f"Routed Team: {routing['display_name']}\n"
            f"Known Patient ID: {patient_id or 'unknown'}\n"
            f"Sender Email: {clean_sender}\n"
            f"Current time: {dt.datetime.now().astimezone().isoformat(timespec='seconds')}\n"
            f"Patient email:\n{combined}"
        )
        master_reply = master.run(prompt)
        outcomes = validate_proposals(conn, session_id)
        reply_text = format_outcomes_reply(master_reply, outcomes)

    assistant_label = (
        "💊 HealSync Pharmacy Partner" if sender_role == "pharmacy"
        else "🩺 HealSync Medical Team" if sender_role == "doctor"
        else "🛡️ HealSync Admin Desk" if sender_role == "admin"
        else "🤖 HealSync AI Care Assistant"
    )
    formatted_body = (
        f"Hello {patient['name'] if patient else 'there'},\n\n"
        f"{reply_text}\n\n"
        f"Reference ID: {ref_id}\n"
        "—\n"
        f"{assistant_label}\n"
        f"(Routed via {routing['routed_address']})"
    )

    status = send_email(
        conn,
        recipient=clean_sender,
        subject=reply_subject,
        body=formatted_body,
        category=category,
        sender_role=sender_role,
        in_reply_to=message_id,
    )
    conn.execute(
        "UPDATE email_inbound_log SET reply_sent = ?, status = ? WHERE message_id = ?",
        (1 if status.startswith("sent_smtp") or status == "logged_local" else 0, status, dedupe_msg_id),
    )
    log_audit(conn, "inbox_auto_reply", "email_auto_replied", clean_sender, f"ref={ref_id} role={sender_role} status={status}")
    conn.commit()
    return {
        "sender": clean_sender,
        "patient_id": patient_id,
        "ref_id": ref_id,
        "routed_role": sender_role,
        "subject": reply_subject,
        "reply": reply_text,
        "delivery_status": status,
    }


def poll_and_reply_inbox(conn: sqlite3.Connection, llm: LocalLLMClient) -> list[dict[str, Any]]:
    """Poll IMAP inbox for unseen emails, route via centralized policy, and reply once."""
    imap_host = os.environ.get("IMAP_HOST", "imap.gmail.com").strip()
    imap_port = int(os.environ.get("IMAP_PORT", "993"))
    imap_user = (os.environ.get("IMAP_USER") or os.environ.get("SMTP_USER") or "").strip()
    imap_pass = (os.environ.get("IMAP_PASS") or os.environ.get("SMTP_PASS") or "").replace(" ", "").strip()
    if not imap_user or not imap_pass:
        raise RuntimeError("IMAP_USER/SMTP_USER and IMAP_PASS/SMTP_PASS must be set to poll inbox.")

    results: list[dict[str, Any]] = []
    last_err: Exception | None = None
    for attempt in range(2):
        try:
            with imaplib.IMAP4_SSL(imap_host, imap_port, timeout=30) as mail:
                mail.login(imap_user, imap_pass)
                mail.select("INBOX")
                typ, data = mail.search(None, "UNSEEN")
                if typ != "OK" or not data or not data[0]:
                    return results

                own_addrs = {
                    imap_user.lower(),
                    os.environ.get("SMTP_USER", "").strip().lower(),
                    os.environ.get("DOCTOR_SMTP_USER", "").strip().lower(),
                    os.environ.get("PHARMACY_SMTP_USER", "").strip().lower(),
                    os.environ.get("LAB_SMTP_USER", "").strip().lower(),
                }

                for num in data[0].split():
                    typ, msg_data = mail.fetch(num, "(RFC822)")
                    if typ != "OK" or not msg_data or not isinstance(msg_data[0], tuple):
                        continue
                    msg = email.message_from_bytes(msg_data[0][1])
                    _, sender_addr = parseaddr(msg.get("From", ""))
                    lower_sender = sender_addr.lower()
                    if (
                        not sender_addr
                        or lower_sender in own_addrs
                        or any(tok in lower_sender for tok in ("noreply", "no-reply", "mailer-daemon", "donotreply"))
                    ):
                        mail.store(num, "+FLAGS", "\\Seen")
                        continue

                    subject = _decode_mime(msg.get("Subject"))
                    body = _extract_body(msg)
                    message_id = msg.get("Message-ID", "")
                    res = process_inbound_email(conn, llm, sender_addr, subject, body, message_id=message_id, send_ack=True)
                    if not res.get("skipped"):
                        results.append(res)
                    mail.store(num, "+FLAGS", "\\Seen")
            return results
        except (imaplib.IMAP4.abort, OSError, TimeoutError) as exc:
            last_err = exc
            if attempt == 0:
                continue
    if last_err is not None:
        raise last_err
    return results
