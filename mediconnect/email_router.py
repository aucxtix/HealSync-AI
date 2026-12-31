"""Smart patient query classification and single-destination email routing."""

from __future__ import annotations

import re
import sqlite3
import uuid
from typing import Any

from .email_policy import init_email_governance_schema

PHARMACY_RE = re.compile(
    r"\b(order|medicine|medicines|pharmacy|delivery|prescription|stock|refill|tablet|capsule|syrup|dose)\b",
    re.IGNORECASE,
)
MEDICAL_RE = re.compile(
    r"\b(pain|fever|discomfort|symptom|side effect|allergy|rash|doctor|report|cbc|blood|diagnosis|cough|dizzy|nausea)\b",
    re.IGNORECASE,
)
ADMIN_ESCALATION_RE = re.compile(
    r"\b(complaint|service problem|report a problem|escalation|billing|abuse|fraud|admin)\b",
    re.IGNORECASE,
)


def classify_and_route_email(
    conn: sqlite3.Connection,
    subject: str,
    body: str,
) -> dict[str, Any]:
    """Deterministically route an inbound email to EXACTLY ONE authorized destination."""
    init_email_governance_schema(conn)
    text = f"{subject}\n{body}".strip()
    ref_id = f"HS-{uuid.uuid4().hex[:6].upper()}"

    if ADMIN_ESCALATION_RE.search(text):
        role = "admin"
        reason = "Service/complaint escalation keyword matched"
    elif PHARMACY_RE.search(text):
        role = "pharmacy"
        reason = "Medicine/order/pharmacy keyword matched"
    elif MEDICAL_RE.search(text):
        role = "doctor"
        reason = "Symptom/medical/report keyword matched"
    else:
        role = "system"
        reason = "General account/platform query routed to System Agent"

    mb = conn.execute(
        "SELECT mailbox_id, email_address, display_name FROM email_mailboxes WHERE role = ? AND active = 1 LIMIT 1",
        (role,),
    ).fetchone()

    return {
        "ref_id": ref_id,
        "routed_role": role,
        "routed_mailbox_id": mb["mailbox_id"] if mb else "SYSTEM_AGENT",
        "routed_address": mb["email_address"] if mb else "mediconnect.system.agent@gmail.com",
        "display_name": mb["display_name"] if mb else "System Agent",
        "reason": reason,
    }
