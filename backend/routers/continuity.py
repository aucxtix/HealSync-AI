"""HealSync AI: Admin onboarding verification, prescription pharmacy consent, and smart reminder responses."""

from __future__ import annotations

import datetime as dt
import secrets
import sqlite3
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from mediconnect.notifications import send_email

from ..auth import audit_actor, get_db, require_roles

router = APIRouter(prefix="/api/continuity", tags=["Onboarding, Pharmacy Consent & Smart Reminders"])

ALLOWED_ORDER_STATUSES = {"Pending", "Accepted", "Rejected", "Processing", "Dispatched", "Delivered"}
ALLOWED_REMINDER_RESPONSES = {"Taken", "Not Taken", "Remind Me Later", "Need Help"}


def ensure_continuity_tables(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS onboarding_verifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entity_type TEXT NOT NULL,
            entity_id TEXT NOT NULL,
            display_name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            credentials_ref TEXT NOT NULL DEFAULT '',
            interview_date TEXT NOT NULL DEFAULT '',
            interview_notes TEXT NOT NULL DEFAULT '',
            verified_by TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL,
            UNIQUE(entity_type, entity_id)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS prescription_consents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            rx_id TEXT NOT NULL UNIQUE,
            patient_id TEXT NOT NULL,
            doctor_id TEXT NOT NULL DEFAULT 'D001',
            medicines_summary TEXT NOT NULL DEFAULT '',
            token TEXT NOT NULL UNIQUE,
            decision TEXT NOT NULL DEFAULT 'pending',
            matched_pharmacy_id TEXT NOT NULL DEFAULT '',
            order_status TEXT NOT NULL DEFAULT 'Awaiting Consent',
            decided_at TEXT NOT NULL DEFAULT '',
            expires_at TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS reminder_responses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reminder_id TEXT NOT NULL,
            patient_id TEXT NOT NULL,
            medicine TEXT NOT NULL,
            response TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            responded_at TEXT NOT NULL
        )
        """
    )

    # Seed default verification records for existing doctors & pharmacies if missing
    now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    for doc_id, doc_name in conn.execute("SELECT doctor_id, name FROM doctors").fetchall():
        conn.execute(
            """
            INSERT OR IGNORE INTO onboarding_verifications
            (entity_type, entity_id, display_name, status, credentials_ref, interview_date, interview_notes, verified_by, updated_at)
            VALUES ('doctor', ?, ?, 'approved', 'NMC-VERIFIED-SEED', ?, 'Initial verified onboarding record.', 'ADMIN01', ?)
            """,
            (doc_id, doc_name, now[:10], now),
        )
    for (ph_id,) in conn.execute("SELECT DISTINCT pharmacy_id FROM stock").fetchall():
        conn.execute(
            """
            INSERT OR IGNORE INTO onboarding_verifications
            (entity_type, entity_id, display_name, status, credentials_ref, interview_date, interview_notes, verified_by, updated_at)
            VALUES ('pharmacy', ?, ?, 'approved', 'DL-VERIFIED-SEED', ?, 'Initial verified pharmacy partner.', 'ADMIN01', ?)
            """,
            (ph_id, f"Pharmacy {ph_id}", now[:10], now),
        )
    conn.commit()


class VerificationActionRequest(BaseModel):
    entity_type: str = Field(pattern="^(doctor|pharmacy)$")
    entity_id: str = Field(min_length=2, max_length=60)
    display_name: str = ""
    credentials_ref: str = ""
    interview_date: str = ""
    interview_notes: str = ""


class ConsentCreateRequest(BaseModel):
    rx_id: str = Field(min_length=2, max_length=64)
    patient_id: str = Field(min_length=2, max_length=64)
    doctor_id: str = "D001"
    medicines_summary: str = Field(min_length=2, max_length=1000)
    expires_hours: int = Field(default=48, ge=1, le=168)


class ConsentRespondRequest(BaseModel):
    decision: str = Field(pattern="^(approve|deny)$")
    token: str = ""


class OrderStatusRequest(BaseModel):
    order_status: str


class ReminderRespondRequest(BaseModel):
    reminder_id: str = Field(default="")
    medicine: str = Field(min_length=1, max_length=200)
    response: str
    note: str = ""


@router.get("/verifications")
def list_verifications(
    entity_type: str = Query(default=""),
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    ensure_continuity_tables(conn)
    if entity_type in ("doctor", "pharmacy"):
        rows = conn.execute(
            "SELECT * FROM onboarding_verifications WHERE entity_type = ? ORDER BY updated_at DESC",
            (entity_type,),
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM onboarding_verifications ORDER BY entity_type, entity_id").fetchall()
    cols = [d[0] for d in conn.execute("SELECT * FROM onboarding_verifications LIMIT 0").description]
    return {"items": [dict(zip(cols, r)) for r in rows]}


@router.post("/verifications/approve")
def approve_verification(
    body: VerificationActionRequest,
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    ensure_continuity_tables(conn)
    if not body.credentials_ref.strip() or not body.interview_notes.strip():
        raise HTTPException(
            status_code=400,
            detail="Physical verification credentials reference and in-person interview notes are required before approval.",
        )
    now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    name = body.display_name.strip() or body.entity_id
    conn.execute(
        """
        INSERT INTO onboarding_verifications
        (entity_type, entity_id, display_name, status, credentials_ref, interview_date, interview_notes, verified_by, updated_at)
        VALUES (?, ?, ?, 'approved', ?, ?, ?, ?, ?)
        ON CONFLICT(entity_type, entity_id) DO UPDATE SET
          display_name=excluded.display_name,
          status='approved',
          credentials_ref=excluded.credentials_ref,
          interview_date=excluded.interview_date,
          interview_notes=excluded.interview_notes,
          verified_by=excluded.verified_by,
          updated_at=excluded.updated_at
        """,
        (
            body.entity_type,
            body.entity_id,
            name,
            body.credentials_ref.strip(),
            body.interview_date.strip() or now[:10],
            body.interview_notes.strip(),
            user["user_id"],
            now,
        ),
    )
    audit_actor(conn, user, f"{body.entity_type}_verification_approved", body.entity_id, body.credentials_ref.strip())
    conn.commit()
    return {"status": "approved", "entity_type": body.entity_type, "entity_id": body.entity_id, "verified_by": user["user_id"]}


@router.post("/verifications/deactivate")
def deactivate_verification(
    body: VerificationActionRequest,
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    ensure_continuity_tables(conn)
    now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    conn.execute(
        """
        UPDATE onboarding_verifications
        SET status = 'deactivated', interview_notes = ?, verified_by = ?, updated_at = ?
        WHERE entity_type = ? AND entity_id = ?
        """,
        (body.interview_notes.strip() or "Deactivated by Admin.", user["user_id"], now, body.entity_type, body.entity_id),
    )
    audit_actor(conn, user, f"{body.entity_type}_verification_deactivated", body.entity_id, "deactivated")
    conn.commit()
    return {"status": "deactivated", "entity_type": body.entity_type, "entity_id": body.entity_id}


@router.post("/consent/request")
def create_consent_request(
    body: ConsentCreateRequest,
    user: dict[str, Any] = Depends(require_roles("doctor", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    ensure_continuity_tables(conn)
    doc_ver = conn.execute(
        "SELECT status FROM onboarding_verifications WHERE entity_type='doctor' AND entity_id=?",
        (body.doctor_id,),
    ).fetchone()
    if doc_ver and doc_ver[0] != "approved":
        raise HTTPException(status_code=403, detail="Only Admin-verified doctors may issue prescriptions.")

    now_dt = dt.datetime.now().astimezone()
    expires_dt = now_dt + dt.timedelta(hours=body.expires_hours)
    token = secrets.token_urlsafe(24)
    conn.execute(
        """
        INSERT INTO prescription_consents
        (rx_id, patient_id, doctor_id, medicines_summary, token, decision, order_status, expires_at, created_at)
        VALUES (?, ?, ?, ?, ?, 'pending', 'Awaiting Consent', ?, ?)
        ON CONFLICT(rx_id) DO UPDATE SET
          medicines_summary=excluded.medicines_summary,
          token=excluded.token,
          expires_at=excluded.expires_at
        """,
        (
            body.rx_id,
            body.patient_id,
            body.doctor_id,
            body.medicines_summary,
            token,
            expires_dt.isoformat(timespec="seconds"),
            now_dt.isoformat(timespec="seconds"),
        ),
    )
    audit_actor(conn, user, "rx_pharmacy_consent_requested", body.rx_id, f"patient={body.patient_id}")
    conn.commit()

    # Best-effort email to patient using role-based sender identity
    pat_row = conn.execute("SELECT email, name FROM patients WHERE patient_id = ?", (body.patient_id,)).fetchone()
    email_status = "skipped"
    if pat_row and pat_row[0]:
        try:
            email_status = send_email(
                conn,
                recipient=pat_row[0],
                subject="Your Prescription — HealSync AI Pharmacy Service",
                body=(
                    f"Hello {pat_row[1]},\n\n"
                    f"Your prescription ({body.rx_id}) has been digitally confirmed.\n"
                    f"Reply YES or NO, or open your HealSync AI Patient Portal to choose:\n"
                    f"  • APPROVE — Use HealSync's verified pharmacy network for fulfilment.\n"
                    f"  • DENY — Purchase medicines independently (your Rx stays private).\n\n"
                    f"Reference ID: {body.rx_id}\n"
                    f"This consent link expires at: {expires_dt.isoformat(timespec='seconds')}\n"
                ),
                category="prescription_consent",
                sender_role="doctor",
                workflow_id=body.rx_id,
                request_version=token,
                policy_context={"doctor_id": body.doctor_id},
            )
        except Exception:
            email_status = "failed"

    return {
        "rx_id": body.rx_id,
        "patient_id": body.patient_id,
        "decision": "pending",
        "expires_at": expires_dt.isoformat(timespec="seconds"),
        "email_status": email_status,
        "token_preview": token[:6] + "...",
        "token": token,
    }


@router.get("/consent")
def list_consents(
    user: dict[str, Any] = Depends(require_roles("patient", "doctor", "pharmacist", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    ensure_continuity_tables(conn)
    base_sql = (
        "SELECT rx_id, patient_id, doctor_id, medicines_summary, decision, "
        "matched_pharmacy_id, order_status, decided_at, expires_at, created_at FROM prescription_consents"
    )
    if user["role"] == "patient":
        rows = conn.execute(f"{base_sql} WHERE patient_id = ? ORDER BY id DESC", (user["linked_entity_id"],)).fetchall()
    elif user["role"] == "pharmacist":
        # NEVER share prescriptions with pharmacies before patient approval!
        rows = conn.execute(f"{base_sql} WHERE decision = 'approved' ORDER BY id DESC").fetchall()
    else:
        rows = conn.execute(f"{base_sql} ORDER BY id DESC").fetchall()

    cols = [
        "rx_id", "patient_id", "doctor_id", "medicines_summary", "decision",
        "matched_pharmacy_id", "order_status", "decided_at", "expires_at", "created_at",
    ]
    return {"items": [dict(zip(cols, r)) for r in rows]}


@router.post("/consent/{rx_id}/respond")
def respond_consent(
    rx_id: str,
    body: ConsentRespondRequest,
    user: dict[str, Any] = Depends(require_roles("patient", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    ensure_continuity_tables(conn)
    row = conn.execute(
        "SELECT rx_id, patient_id, token, expires_at, decision FROM prescription_consents WHERE rx_id = ?",
        (rx_id,),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Prescription consent request not found.")
    _, patient_id, stored_token, expires_at, _ = row

    if user["role"] == "patient" and user["linked_entity_id"] != patient_id:
        raise HTTPException(status_code=403, detail="You may only respond to your own prescription consent.")
    if body.token and body.token != stored_token:
        raise HTTPException(status_code=403, detail="Invalid consent token.")

    now_dt = dt.datetime.now().astimezone()
    if expires_at and dt.datetime.fromisoformat(expires_at) < now_dt:
        raise HTTPException(status_code=410, detail="This consent link has expired.")

    now = now_dt.isoformat(timespec="seconds")
    if body.decision == "approve":
        # Match only Admin-verified pharmacies!
        ph_row = conn.execute(
            "SELECT entity_id FROM onboarding_verifications WHERE entity_type='pharmacy' AND status='approved' ORDER BY id ASC LIMIT 1"
        ).fetchone()
        matched_ph = ph_row[0] if ph_row else ""
        order_status = "Pending" if matched_ph else "No Verified Pharmacy Available"
        conn.execute(
            "UPDATE prescription_consents SET decision='approved', matched_pharmacy_id=?, order_status=?, decided_at=? WHERE rx_id=?",
            (matched_ph, order_status, now, rx_id),
        )
        audit_actor(conn, user, "rx_pharmacy_consent_approved", rx_id, f"matched_pharmacy={matched_ph or 'none'}")
        conn.commit()
        return {"rx_id": rx_id, "decision": "approved", "matched_pharmacy_id": matched_ph, "order_status": order_status, "decided_at": now}

    # DENY — do not forward Rx to any pharmacy
    conn.execute(
        "UPDATE prescription_consents SET decision='denied', matched_pharmacy_id='', order_status='Declined', decided_at=? WHERE rx_id=?",
        (now, rx_id),
    )
    audit_actor(conn, user, "rx_pharmacy_consent_denied", rx_id, "independent_purchase")
    conn.commit()
    return {"rx_id": rx_id, "decision": "denied", "matched_pharmacy_id": "", "order_status": "Declined", "decided_at": now}


@router.post("/consent/{rx_id}/order-status")
def update_order_status(
    rx_id: str,
    body: OrderStatusRequest,
    user: dict[str, Any] = Depends(require_roles("pharmacist", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    ensure_continuity_tables(conn)
    if body.order_status not in ALLOWED_ORDER_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid order status. Allowed: {sorted(ALLOWED_ORDER_STATUSES)}")
    row = conn.execute("SELECT decision FROM prescription_consents WHERE rx_id = ?", (rx_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Consent request not found.")
    if row[0] != "approved":
        raise HTTPException(status_code=403, detail="Cannot fulfil a prescription before patient approval.")

    conn.execute("UPDATE prescription_consents SET order_status=? WHERE rx_id=?", (body.order_status, rx_id))
    audit_actor(conn, user, "rx_order_status_updated", rx_id, body.order_status)
    conn.commit()
    return {"rx_id": rx_id, "order_status": body.order_status}


@router.post("/reminders/respond")
def respond_reminder(
    body: ReminderRespondRequest,
    user: dict[str, Any] = Depends(require_roles("patient")),
    conn: sqlite3.Connection = Depends(get_db),
):
    ensure_continuity_tables(conn)
    if body.response not in ALLOWED_REMINDER_RESPONSES:
        raise HTTPException(status_code=400, detail=f"Allowed responses: {sorted(ALLOWED_REMINDER_RESPONSES)}")
    from mediconnect.voice_reminders import record_adherence_event_response
    from ..config import VOICE_DIR

    res = record_adherence_event_response(
        conn,
        user["linked_entity_id"],
        body.medicine.strip(),
        body.response,
        note=body.note.strip(),
        output_dir=VOICE_DIR,
        send_emails=True,
    )
    now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    rem_id = res["event_id"]
    audit_actor(conn, user, "smart_reminder_response", rem_id, f"{body.medicine}:{body.response}")
    conn.commit()
    return {
        "reminder_id": rem_id,
        "medicine": body.medicine,
        "response": body.response,
        "responded_at": now,
        "consecutive_missed": res["consecutive_missed"],
        "voice_triggered": res["voice_triggered"],
        "voice_triggered_now": res["voice_triggered_now"],
    }


@router.get("/reminders/history")
def reminder_history(
    user: dict[str, Any] = Depends(require_roles("patient", "doctor", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    ensure_continuity_tables(conn)
    if user["role"] == "patient":
        rows = conn.execute(
            "SELECT reminder_id, patient_id, medicine, response, note, responded_at FROM reminder_responses WHERE patient_id=? ORDER BY id DESC LIMIT 50",
            (user["linked_entity_id"],),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT reminder_id, patient_id, medicine, response, note, responded_at FROM reminder_responses ORDER BY id DESC LIMIT 100"
        ).fetchall()
    cols = ["reminder_id", "patient_id", "medicine", "response", "note", "responded_at"]
    return {"items": [dict(zip(cols, r)) for r in rows]}
