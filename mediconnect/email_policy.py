"""Centralized Role-Based Email Governance & Hard Recipient Authorization."""

from __future__ import annotations

import datetime as dt
import hashlib
import os
import re
import sqlite3
from dataclasses import dataclass
from typing import Any

from .db import log_audit

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")

# Explicit deterministic emergency reasons permitted for Medical Agent self-email
ALLOWED_SELF_EMAIL_EMERGENCIES = {
    "critical_delivery_failure",
    "emergency_workflow_alert",
    "emergency_recovery_event",
}

GOVERNANCE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS email_mailboxes (
    mailbox_id TEXT PRIMARY KEY,
    email_address TEXT NOT NULL,
    display_name TEXT NOT NULL,
    role TEXT NOT NULL,
    smtp_ref TEXT NOT NULL DEFAULT '',
    imap_ref TEXT NOT NULL DEFAULT '',
    can_send INTEGER NOT NULL DEFAULT 1,
    can_receive INTEGER NOT NULL DEFAULT 1,
    self_email_policy TEXT NOT NULL DEFAULT 'blocked',
    active INTEGER NOT NULL DEFAULT 1,
    allowed_categories TEXT NOT NULL DEFAULT '*',
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS email_permission_matrix (
    sender_role TEXT NOT NULL,
    recipient_role TEXT NOT NULL,
    allowed INTEGER NOT NULL DEFAULT 0,
    constraint_note TEXT NOT NULL DEFAULT '',
    allowed_categories TEXT NOT NULL DEFAULT '*',
    updated_by TEXT NOT NULL DEFAULT 'system',
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (sender_role, recipient_role)
);

CREATE TABLE IF NOT EXISTS email_templates (
    template_key TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    subject_template TEXT NOT NULL,
    body_template TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'general',
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS email_inbound_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id TEXT UNIQUE NOT NULL,
    thread_id TEXT NOT NULL DEFAULT '',
    sender_email TEXT NOT NULL,
    sender_role TEXT NOT NULL DEFAULT '',
    subject TEXT NOT NULL DEFAULT '',
    routed_role TEXT NOT NULL DEFAULT '',
    routed_mailbox TEXT NOT NULL DEFAULT '',
    routing_reason TEXT NOT NULL DEFAULT '',
    ref_id TEXT NOT NULL DEFAULT '',
    ack_sent INTEGER NOT NULL DEFAULT 0,
    reply_sent INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'received',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS email_config_audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    actor TEXT NOT NULL,
    change_type TEXT NOT NULL,
    target TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT ''
);
"""

# Default sender -> recipient permission matrix (editable by Admin in DB)
DEFAULT_MATRIX: list[tuple[str, str, int, str]] = [
    # ADMIN
    ("admin", "admin", 1, "Allowed"),
    ("admin", "system", 1, "Allowed"),
    ("admin", "doctor", 1, "Allowed"),
    ("admin", "pharmacy", 1, "Allowed"),
    ("admin", "lab", 1, "Allowed"),
    ("admin", "patient", 1, "Allowed by policy"),
    # SYSTEM AGENT
    ("system", "admin", 1, "Allowed"),
    ("system", "system", 0, "Self-email restricted"),
    ("system", "doctor", 1, "Authorized workflow"),
    ("system", "pharmacy", 1, "Authorized workflow"),
    ("system", "lab", 1, "Authorized workflow"),
    ("system", "patient", 1, "Relevant support/reminder only"),
    # MEDICAL AGENT / DOCTOR
    ("doctor", "admin", 1, "Allowed"),
    ("doctor", "system", 1, "Allowed"),
    ("doctor", "doctor", 0, "Self blocked (emergency exception only)"),
    ("doctor", "pharmacy", 1, "Prescription fulfilment only"),
    ("doctor", "lab", 1, "Test orders/reports"),
    ("doctor", "patient", 1, "Assigned patients only"),
    # PHARMACY AGENT
    ("pharmacy", "admin", 1, "Allowed"),
    ("pharmacy", "system", 1, "Allowed"),
    ("pharmacy", "doctor", 1, "Prescription clarification only"),
    ("pharmacy", "pharmacy", 0, "Self blocked"),
    ("pharmacy", "lab", 0, "Not permitted"),
    ("pharmacy", "patient", 1, "Order-related patients only"),
    # LAB TECHNICIAN
    ("lab", "admin", 1, "Allowed"),
    ("lab", "system", 1, "Allowed"),
    ("lab", "doctor", 1, "Assigned report/order"),
    ("lab", "pharmacy", 0, "Not permitted"),
    ("lab", "lab", 0, "Self blocked"),
    ("lab", "patient", 1, "Assigned collection only"),
    # PATIENT
    ("patient", "admin", 1, "Escalation policy only"),
    ("patient", "system", 1, "Allowed"),
    ("patient", "doctor", 1, "Relevant medical query only"),
    ("patient", "pharmacy", 1, "Order/medicine query only"),
    ("patient", "lab", 0, "Route via System/Medical"),
    ("patient", "patient", 0, "Blocked (no patient-to-patient mail)"),
]


def _default_mailboxes() -> list[tuple[str, str, str, str, str, str, str]]:
    admin_addr = os.environ.get("ADMIN_EMAIL", "").strip() or os.environ.get("SMTP_USER", "").strip() or "mediconnect.system.agent@gmail.com"
    sys_addr = os.environ.get("SMTP_FROM", "").strip() or os.environ.get("SMTP_USER", "").strip() or "mediconnect.system.agent@gmail.com"
    doc_addr = os.environ.get("DOCTOR_SMTP_FROM", "").strip() or os.environ.get("DOCTOR_SMTP_USER", "").strip() or "mediconnect.doctor7@gmail.com"
    pharm_addr = os.environ.get("PHARMACY_SMTP_FROM", "").strip() or os.environ.get("PHARMACY_SMTP_USER", "").strip() or "mediconnect.pharma07@gmail.com"
    # Lab assistant email currently uses system.agent for outbound until instructed
    lab_addr = os.environ.get("LAB_ACTIVE_FROM", "").strip() or sys_addr
    pat_addr = os.environ.get("PATIENT_SMTP_FROM", "").strip() or os.environ.get("PATIENT_SMTP_USER", "").strip() or "furatixxx@gmail.com"

    return [
        ("ADMIN", admin_addr, "HealSync Admin (system.az)", "admin", "SMTP_*", "IMAP_*", "allowed"),
        ("SYSTEM_AGENT", sys_addr, "System Agent", "system", "SMTP_*", "IMAP_*", "restricted"),
        ("MEDICAL_AGENT", doc_addr, "Medical Agent (Doctor)", "doctor", "DOCTOR_SMTP_*", "", "emergency_only"),
        ("PHARMACY_AGENT", pharm_addr, "Pharmacy Agent", "pharmacy", "PHARMACY_SMTP_*", "", "blocked"),
        ("LAB_AGENT", lab_addr, "Lab Technician (via System Agent)", "lab", "SMTP_*", "", "blocked"),
        ("PATIENT_DEFAULT", pat_addr, "Primary Patient (P001)", "patient", "PATIENT_SMTP_*", "", "blocked"),
    ]


def sanitize_header(value: str) -> str:
    """Prevent email header injection by stripping CR/LF characters."""
    return re.sub(r"[\r\n]+", " ", str(value or "")).strip()


def init_email_governance_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(GOVERNANCE_SCHEMA_SQL)
    if conn.execute("SELECT COUNT(*) FROM email_mailboxes").fetchone()[0] == 0:
        for mb_id, addr, name, role, smtp_ref, imap_ref, self_pol in _default_mailboxes():
            conn.execute(
                "INSERT INTO email_mailboxes (mailbox_id, email_address, display_name, role, smtp_ref, imap_ref, self_email_policy) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (mb_id, addr, name, role, smtp_ref, imap_ref, self_pol),
            )
    if conn.execute("SELECT COUNT(*) FROM email_permission_matrix").fetchone()[0] == 0:
        for sr, rr, allowed, note in DEFAULT_MATRIX:
            conn.execute(
                "INSERT INTO email_permission_matrix (sender_role, recipient_role, allowed, constraint_note) "
                "VALUES (?, ?, ?, ?)",
                (sr, rr, allowed, note),
            )
    conn.commit()


def _resolve_recipient_role(conn: sqlite3.Connection, recipient: str) -> tuple[str, str]:
    """Identify the registered role and linked entity ID of a recipient email address."""
    norm = recipient.strip().lower()

    # Check patients first (exact user-facing role)
    pat = conn.execute("SELECT patient_id FROM patients WHERE lower(email) = ?", (norm,)).fetchone()
    if pat:
        return "patient", pat["patient_id"]
    pat_em = conn.execute("SELECT patient_id FROM patients WHERE lower(emergency_contact_email) = ?", (norm,)).fetchone()
    if pat_em:
        return "admin", pat_em["patient_id"]

    # Check doctors
    doc = conn.execute("SELECT doctor_id FROM doctors WHERE lower(email) = ?", (norm,)).fetchone()
    if doc:
        return "doctor", doc["doctor_id"]

    # Check pharmacy stock emails
    ph = conn.execute("SELECT pharmacy_id FROM stock WHERE lower(pharmacy_email) = ? LIMIT 1", (norm,)).fetchone()
    if ph:
        return "pharmacy", ph["pharmacy_id"]

    # Check registered mailboxes
    mb = conn.execute("SELECT role, mailbox_id FROM email_mailboxes WHERE lower(email_address) = ? AND active = 1 LIMIT 1", (norm,)).fetchone()
    if mb:
        return mb["role"], mb["mailbox_id"]

    # Check users table
    usr = conn.execute("SELECT role, linked_entity_id FROM users WHERE lower(email) = ? AND status = 'active' LIMIT 1", (norm,)).fetchone()
    if usr:
        r = usr["role"]
        if r == "pharmacist":
            r = "pharmacy"
        elif r == "lab_tech":
            r = "lab"
        return r, usr["linked_entity_id"]

    return "", ""


@dataclass
class EmailAuthDecision:
    allowed: bool
    sender_role: str
    recipient_role: str
    reason: str
    is_emergency_exception: bool = False


def authorize_email_send(
    conn: sqlite3.Connection,
    sender_identity: str,
    recipient: str,
    context: dict[str, Any] | None = None,
) -> EmailAuthDecision:
    """Single authoritative policy gate for ALL outgoing emails.

    No agent, route, or fallback may send SMTP directly without passing this check.
    """
    init_email_governance_schema(conn)
    ctx = context or {}
    sender_role = sender_identity.strip().lower()
    if sender_role == "pharmacist":
        sender_role = "pharmacy"
    elif sender_role == "lab_tech":
        sender_role = "lab"
    elif sender_role in {"medical", "medical_agent"}:
        sender_role = "doctor"
    elif sender_role in {"pharmacy_agent"}:
        sender_role = "pharmacy"
    elif sender_role in {"system_agent"}:
        sender_role = "system"

    clean_recipient = sanitize_header(recipient).lower()
    if not clean_recipient or not EMAIL_RE.match(clean_recipient):
        decision = EmailAuthDecision(False, sender_role, "unknown", "Invalid recipient email format.")
        log_audit(conn, f"email_policy:{sender_role}", "email_blocked", clean_recipient or "empty", decision.reason)
        return decision

    # 1. Verify sender mailbox is registered & active
    mb = conn.execute(
        "SELECT * FROM email_mailboxes WHERE lower(role) = ? AND active = 1 LIMIT 1",
        (sender_role,),
    ).fetchone()
    if not mb or not bool(mb["can_send"]):
        decision = EmailAuthDecision(False, sender_role, "unknown", f"Sender role '{sender_role}' mailbox is inactive or not allowed to send.")
        log_audit(conn, f"email_policy:{sender_role}", "email_blocked", clean_recipient, decision.reason)
        return decision

    # 2. Verify recipient is registered / explicitly authorized (NO arbitrary external emails)
    recipient_role, recipient_entity = _resolve_recipient_role(conn, clean_recipient)
    if not recipient_role:
        decision = EmailAuthDecision(
            False,
            sender_role,
            "external",
            "Blocked arbitrary external recipient: address is not registered in HealSync AI.",
        )
        log_audit(conn, f"email_policy:{sender_role}", "email_blocked_external", clean_recipient, decision.reason)
        return decision

    # 3. Deterministic self-email check (especially strict for Medical & Pharmacy Agents)
    sender_addr = mb["email_address"].strip().lower()
    is_self = (clean_recipient == sender_addr) or (sender_role == recipient_role and sender_role in {"doctor", "pharmacy", "lab"})
    if sender_role == "system" and recipient_role == "admin":
        is_self = False
    if is_self and sender_role != "admin":
        emergency_code = str(ctx.get("emergency_reason") or "").strip().lower()
        if sender_role == "doctor" and mb["self_email_policy"] == "emergency_only" and emergency_code in ALLOWED_SELF_EMAIL_EMERGENCIES:
            idem = ctx.get("idempotency_key") or hashlib.sha256(f"{sender_role}:{clean_recipient}:{emergency_code}:{dt.date.today()}".encode()).hexdigest()[:16]
            log_audit(
                conn,
                f"email_policy:{sender_role}",
                "emergency_self_email_allowed",
                clean_recipient,
                f"reason={emergency_code} idem={idem}",
            )
            return EmailAuthDecision(True, sender_role, recipient_role, f"Emergency self-email exception ({emergency_code}).", is_emergency_exception=True)

        decision = EmailAuthDecision(
            False,
            sender_role,
            recipient_role,
            f"Self-email blocked by policy for role '{sender_role}'.",
        )
        log_audit(conn, f"email_policy:{sender_role}", "email_blocked_self", clean_recipient, decision.reason)
        return decision

    # 4. Check centralized permission matrix
    perm = conn.execute(
        "SELECT allowed, constraint_note FROM email_permission_matrix WHERE sender_role = ? AND recipient_role = ?",
        (sender_role, recipient_role),
    ).fetchone()
    if not perm or not bool(perm["allowed"]):
        note = perm["constraint_note"] if perm else "No rule defined"
        decision = EmailAuthDecision(
            False,
            sender_role,
            recipient_role,
            f"Policy denies {sender_role} -> {recipient_role} ({note}).",
        )
        log_audit(conn, f"email_policy:{sender_role}", "email_blocked_policy", clean_recipient, decision.reason)
        return decision

    # 5. Object-level / patient assignment enforcement when context specifies a patient_id
    if recipient_role == "patient" and sender_role == "doctor" and ctx.get("doctor_id"):
        pat = conn.execute("SELECT treating_doctor_id FROM patients WHERE patient_id = ?", (recipient_entity,)).fetchone()
        if pat and pat["treating_doctor_id"] != ctx["doctor_id"]:
            decision = EmailAuthDecision(False, sender_role, recipient_role, "Doctor cannot email an unassigned patient.")
            log_audit(conn, f"email_policy:{sender_role}", "email_blocked_assignment", clean_recipient, decision.reason)
            return decision

    if recipient_role == "patient" and sender_role == "pharmacy" and ctx.get("require_order"):
        has_order = conn.execute(
            "SELECT 1 FROM tasks WHERE patient_id = ? AND type = 'pharmacy_order' LIMIT 1",
            (recipient_entity,),
        ).fetchone()
        if not has_order:
            decision = EmailAuthDecision(False, sender_role, recipient_role, "Pharmacy cannot email patient without an active order.")
            log_audit(conn, f"email_policy:{sender_role}", "email_blocked_no_order", clean_recipient, decision.reason)
            return decision

    return EmailAuthDecision(True, sender_role, recipient_role, "Authorized by email permission matrix.")
