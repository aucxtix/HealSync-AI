"""Approved email templates with safe placeholder rendering (no recipient injection)."""

from __future__ import annotations

import sqlite3
from typing import Any

from .email_policy import init_email_governance_schema

DEFAULT_TEMPLATES: list[tuple[str, str, str, str, str]] = [
    ("patient_welcome", "Patient Welcome", "Welcome to HealSync AI", "Hello {name},\n\nYour HealSync AI account ({patient_id}) is ready.\n\nWarm regards,\nHealSync AI", "onboarding"),
    ("appointment_confirmed", "Appointment Confirmation", "📅 HealSync AI: Appointment Confirmed", "Hello {name},\n\nYour appointment is confirmed.\n{details}\n\nWarm regards,\nHealSync AI", "appointment_reminder"),
    ("prescription_notice", "Prescription Notification", "🩺 HealSync AI: New Prescription", "Hello {name},\n\nYour treating doctor issued a new digital prescription:\n{details}\n\n— HealSync Medical Team", "doctor_prescription"),
    ("pharmacy_order_update", "Pharmacy Order Update", "💊 HealSync AI: Order Update — {status}", "Hello {name},\n\nYour order ({summary}) is now: {status}.\n\n— HealSync Pharmacy", "delivery_update"),
    ("medicine_reminder", "Medicine Reminder", "💊 HealSync AI: Medicine Dose Reminder", "Hello {name},\n\nTime for your dose: {summary}\nReply YES or NO.\n\nHealSync AI", "medicine_reminder"),
    ("recovery_followup", "Recovery Follow-up", "📊 HealSync AI: Recovery Check-in Summary", "Hello {name},\n\nStructured trend: {trend} ({severity}).\n{follow_up}\n\nHealSync AI", "recovery"),
    ("lab_report_notice", "Lab Report Notification", "🔬 HealSync AI: Lab Report Update", "Hello {name},\n\nYour lab report ({test_name}) status is: {status}.\nPlease sign in to the portal to view securely.\n\nHealSync AI", "lab_report"),
    ("emergency_alert", "Emergency Alert", "🚨 URGENT HealSync AI Emergency Alert", "Emergency alert for {name} ({patient_id}): {details}\nPlease call 112 immediately.", "emergency_escalation"),
    ("admin_escalation", "Admin Escalation", "⚠️ HealSync AI: Operational Escalation", "Escalation [{ref_id}]: {details}", "admin_escalation"),
    ("auto_acknowledgement", "Auto Acknowledgement", "Re: {subject}", "Hello {name},\n\nYour request has been received by HealSync AI and routed to the {team}.\nYour reference ID is {ref_id}.\n\n— HealSync AI", "acknowledgement"),
]


def seed_email_templates(conn: sqlite3.Connection) -> None:
    init_email_governance_schema(conn)
    for key, title, subj, body, cat in DEFAULT_TEMPLATES:
        conn.execute(
            "INSERT OR IGNORE INTO email_templates (template_key, title, subject_template, body_template, category) "
            "VALUES (?, ?, ?, ?, ?)",
            (key, title, subj, body, cat),
        )
    conn.commit()


def render_template(conn: sqlite3.Connection, template_key: str, variables: dict[str, Any]) -> tuple[str, str]:
    seed_email_templates(conn)
    row = conn.execute("SELECT subject_template, body_template FROM email_templates WHERE template_key = ?", (template_key,)).fetchone()
    if not row:
        raise ValueError(f"Unknown template '{template_key}'")
    safe_vars = {k: str(v) for k, v in variables.items()}
    subject = row["subject_template"].format_map(_DefaultDict(safe_vars))
    body = row["body_template"].format_map(_DefaultDict(safe_vars))
    return subject, body


class _DefaultDict(dict):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"
