"""Inbound email polling and AI auto-reply for `mediconnect.system.agent@gmail.com`."""

from __future__ import annotations

import datetime as dt
import email
import imaplib
import os
import re
import sqlite3
from email.header import decode_header
from email.utils import parseaddr
from typing import Any

from .agents import build_medi_connect_agent
from .db import log_audit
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


ORDER_QUERY_REGEX = re.compile(
    r"\b(order|medicine|medicines|pharmacy|delivery|prescription|stock|refill|tablet|capsule|syrup)\b",
    re.IGNORECASE,
)


def _is_order_related(subject: str, body: str) -> bool:
    return bool(ORDER_QUERY_REGEX.search(f"{subject}\n{body}"))


def process_inbound_email(
    conn: sqlite3.Connection,
    llm: LocalLLMClient,
    sender_email: str,
    subject: str,
    body: str,
    message_id: str = "",
) -> dict[str, Any]:
    """Process one patient email through Emergency Gate -> Master Agent -> Rules Engine and reply."""
    patient = conn.execute(
        "SELECT * FROM patients WHERE lower(email) = lower(?)", (sender_email.strip(),)
    ).fetchone()
    patient_id = patient["patient_id"] if patient else ""
    session_id = f"email_{sender_email.strip().lower()}"
    combined = f"Subject: {subject}\n{body}".strip()

    emergency = check_emergency(conn, session_id, combined, patient_id=patient_id)
    if emergency:
        reply_text = emergency
    else:
        master = build_medi_connect_agent(conn, llm)
        prompt = (
            f"Session ID: {session_id}\n"
            f"Known Patient ID: {patient_id or 'unknown'}\n"
            f"Sender Email: {sender_email}\n"
            f"Current time: {dt.datetime.now().astimezone().isoformat(timespec='seconds')}\n"
            f"Patient email:\n{combined}"
        )
        master_reply = master.run(prompt)
        outcomes = validate_proposals(conn, session_id)
        reply_text = format_outcomes_reply(master_reply, outcomes)

    reply_subject = subject if subject.lower().startswith("re:") else f"Re: {subject or 'HealSync AI'}"
    is_order = (not emergency) and _is_order_related(subject, body)
    sender_role = "pharmacy" if is_order else "system"
    assistant_label = "💊 HealSync Pharmacy Partner" if is_order else "🤖 HealSync AI Care Assistant"
    sender_addr_label = (
        os.environ.get("PHARMACY_SMTP_FROM", "").strip()
        or os.environ.get("PHARMACY_SMTP_USER", "").strip()
        or "mediconnect.pharma07@gmail.com"
        if is_order
        else "mediconnect.system.agent@gmail.com"
    )
    formatted_body = (
        f"Hello {patient['name'] if patient else 'there'},\n\n"
        f"{reply_text}\n\n"
        "—\n"
        f"{assistant_label}\n"
        f"(Automated response from {sender_addr_label})"
    )
    status = send_email(
        conn,
        recipient=sender_email,
        subject=reply_subject,
        body=formatted_body,
        category="pharmacy_order_reply" if is_order else "email_auto_reply",
        sender_role=sender_role,
        in_reply_to=message_id,
    )
    log_audit(
        conn,
        "inbox_auto_reply",
        "email_auto_replied",
        sender_email,
        f"subject={reply_subject} status={status}",
    )
    return {
        "sender": sender_email,
        "patient_id": patient_id,
        "subject": reply_subject,
        "reply": reply_text,
        "delivery_status": status,
    }


def poll_and_reply_inbox(conn: sqlite3.Connection, llm: LocalLLMClient) -> list[dict[str, Any]]:
    """Poll IMAP inbox for unseen emails, auto-reply with HealSync AI, and mark them read."""
    imap_host = os.environ.get("IMAP_HOST", "imap.gmail.com").strip()
    imap_port = int(os.environ.get("IMAP_PORT", "993"))
    imap_user = (os.environ.get("IMAP_USER") or os.environ.get("SMTP_USER") or "").strip()
    imap_pass = (os.environ.get("IMAP_PASS") or os.environ.get("SMTP_PASS") or "").strip()
    if not imap_user or not imap_pass:
        raise RuntimeError("IMAP_USER/SMTP_USER and IMAP_PASS/SMTP_PASS must be set to poll inbox.")

    results: list[dict[str, Any]] = []
    with imaplib.IMAP4_SSL(imap_host, imap_port, timeout=15) as mail:
        mail.login(imap_user, imap_pass)
        mail.select("INBOX")
        typ, data = mail.search(None, "UNSEEN")
        if typ != "OK" or not data or not data[0]:
            return results

        for num in data[0].split():
            typ, msg_data = mail.fetch(num, "(RFC822)")
            if typ != "OK" or not msg_data or not isinstance(msg_data[0], tuple):
                continue
            msg = email.message_from_bytes(msg_data[0][1])
            _, sender_addr = parseaddr(msg.get("From", ""))
            lower_sender = sender_addr.lower()
            own_addrs = {
                imap_user.lower(),
                os.environ.get("SMTP_USER", "").strip().lower(),
                os.environ.get("DOCTOR_SMTP_USER", "").strip().lower(),
                os.environ.get("PHARMACY_SMTP_USER", "").strip().lower(),
            }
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
            res = process_inbound_email(conn, llm, sender_addr, subject, body, message_id=message_id)
            results.append(res)
            mail.store(num, "+FLAGS", "\\Seen")

    return results
