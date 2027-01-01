"""Doctor portal: assigned patients, slots, clinical notes, prescriptions (versioned), and test orders."""

from __future__ import annotations

import json
import sqlite3
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from mediconnect.rules import submit_doctor_order

from ..auth import audit_actor, ensure_patient_access, get_db, require_roles
from ..report_utils import attach_report_files

router = APIRouter(prefix="/api/doctor", tags=["Doctor Portal"])


class SlotCreateRequest(BaseModel):
    slot_time: str = Field(min_length=5, max_length=64)
    visit_type: str = Field(default="teleconsultation")


class ClinicalNoteRequest(BaseModel):
    patient_id: str
    note_text: str = Field(min_length=3, max_length=4000)
    appointment_task_id: str = ""


class PrescriptionCreateRequest(BaseModel):
    patient_id: str
    item: str = Field(min_length=2, max_length=160)
    strength: str = ""
    dosage: str = ""
    frequency: str = ""
    duration: str = ""
    quantity: int = Field(default=1, ge=1, le=500)
    notes: str = ""
    warnings: str = ""
    follow_up_date: str = ""


class PrescriptionAmendRequest(BaseModel):
    item: str
    strength: str = ""
    dosage: str = ""
    frequency: str = ""
    duration: str = ""
    quantity: int = Field(default=1, ge=1, le=500)
    notes: str = ""
    change_reason: str = Field(min_length=3, max_length=500)


class TestOrderCreateRequest(BaseModel):
    patient_id: str
    test_name: str = Field(min_length=2, max_length=160)
    notes: str = ""
    request_home_collection: bool = False


@router.get("/dashboard")
def doctor_dashboard(
    user: dict[str, Any] = Depends(require_roles("doctor")),
    conn: sqlite3.Connection = Depends(get_db),
):
    did = user["linked_entity_id"]
    doc = conn.execute("SELECT * FROM doctors WHERE doctor_id = ?", (did,)).fetchone()
    patients = [dict(r) for r in conn.execute("SELECT * FROM patients WHERE treating_doctor_id = ?", (did,)).fetchall()]
    pids = [p["patient_id"] for p in patients]

    slots = [dict(r) for r in conn.execute("SELECT * FROM slots WHERE doctor_id = ? ORDER BY slot_time", (did,)).fetchall()]
    appointments = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM tasks WHERE type = 'booking' AND doctor_id = ? ORDER BY id DESC LIMIT 20", (did,)
        ).fetchall()
    ]
    prescriptions = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM tasks WHERE type = 'prescription' AND doctor_id = ? ORDER BY id DESC LIMIT 20", (did,)
        ).fetchall()
    ]
    pending_reports = attach_report_files(
        conn,
        [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM labs WHERE treating_doctor_id = ? ORDER BY id DESC LIMIT 20", (did,)
            ).fetchall()
        ],
    )

    adherence_alerts = []
    recovery_concerns = []
    if pids:
        q = ",".join("?" for _ in pids)
        adherence_alerts = [
            dict(r)
            for r in conn.execute(
                f"SELECT * FROM adherence_logs WHERE patient_id IN ({q}) AND escalated = 1 ORDER BY id DESC LIMIT 10",
                pids,
            ).fetchall()
        ]
        recovery_concerns = [
            dict(r)
            for r in conn.execute(
                f"SELECT * FROM recovery_checkins WHERE patient_id IN ({q}) AND (trend = 'Worse' OR severity IN ('Moderate', 'Severe')) ORDER BY id DESC LIMIT 10",
                pids,
            ).fetchall()
        ]

    return {
        "doctor": dict(doc) if doc else None,
        "assigned_patients_count": len(patients),
        "appointments": appointments,
        "slots": slots,
        "prescriptions": prescriptions,
        "reports": pending_reports,
        "adherence_alerts": adherence_alerts,
        "recovery_concerns": recovery_concerns,
        "stats": {
            "total_patients": len(patients),
            "open_slots": sum(1 for s in slots if not s["is_booked"]),
            "booked_slots": sum(1 for s in slots if s["is_booked"]),
            "active_prescriptions": sum(1 for p in prescriptions if p["status"] == "active"),
            "adherence_alerts": len(adherence_alerts),
        },
    }


@router.get("/patients")
def list_assigned_patients(
    search: str = Query(default=""),
    user: dict[str, Any] = Depends(require_roles("doctor")),
    conn: sqlite3.Connection = Depends(get_db),
):
    did = user["linked_entity_id"]
    rows = conn.execute(
        "SELECT * FROM patients WHERE treating_doctor_id = ? AND (lower(name) LIKE lower(?) OR lower(patient_id) LIKE lower(?))",
        (did, f"%{search.strip()}%", f"%{search.strip()}%"),
    ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.get("/patients/{patient_id}")
def get_patient_detail(
    patient_id: str,
    user: dict[str, Any] = Depends(require_roles("doctor", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    ensure_patient_access(conn, user, patient_id)
    patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    mp = conn.execute("SELECT * FROM medical_profiles WHERE patient_id = ?", (patient_id,)).fetchone()
    notes = [
        dict(r)
        for r in conn.execute("SELECT * FROM clinical_notes WHERE patient_id = ? ORDER BY id DESC", (patient_id,)).fetchall()
    ]
    prescriptions = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM tasks WHERE patient_id = ? AND type = 'prescription' ORDER BY id DESC", (patient_id,)
        ).fetchall()
    ]
    for p in prescriptions:
        p["versions"] = [
            dict(v)
            for v in conn.execute(
                "SELECT * FROM prescription_versions WHERE task_id = ? ORDER BY version DESC", (p["task_id"],)
            ).fetchall()
        ]
    reports = [dict(r) for r in conn.execute("SELECT * FROM labs WHERE patient_id = ? ORDER BY id DESC", (patient_id,)).fetchall()]
    checkins = [
        dict(r)
        for r in conn.execute("SELECT * FROM recovery_checkins WHERE patient_id = ? ORDER BY id DESC", (patient_id,)).fetchall()
    ]
    adherence = [
        dict(r)
        for r in conn.execute("SELECT * FROM adherence_logs WHERE patient_id = ? ORDER BY id DESC", (patient_id,)).fetchall()
    ]
    audit_actor(conn, user, "patient_record_accessed", patient_id, "Doctor viewed clinical chart")
    return {
        "patient": dict(patient),
        "medical_profile": dict(mp) if mp else None,
        "clinical_notes": notes,
        "prescriptions": prescriptions,
        "reports": reports,
        "recovery_checkins": checkins,
        "adherence_logs": adherence,
    }


@router.post("/slots", status_code=201)
def create_slot(
    body: SlotCreateRequest,
    user: dict[str, Any] = Depends(require_roles("doctor")),
    conn: sqlite3.Connection = Depends(get_db),
):
    vt = body.visit_type.strip().lower()
    if vt not in {"teleconsultation", "opd"}:
        raise HTTPException(status_code=400, detail="visit_type must be 'teleconsultation' or 'opd'.")
    slot_id = f"S{uuid.uuid4().hex[:5].upper()}"
    conn.execute(
        "INSERT INTO slots (slot_id, doctor_id, slot_time, visit_type, is_booked) VALUES (?, ?, ?, ?, 0)",
        (slot_id, user["linked_entity_id"], body.slot_time.strip(), vt),
    )
    audit_actor(conn, user, "slot_created", slot_id, f"{vt} @ {body.slot_time}")
    conn.commit()
    return {"slot_id": slot_id, "doctor_id": user["linked_entity_id"], "slot_time": body.slot_time.strip(), "visit_type": vt, "is_booked": 0}


@router.delete("/slots/{slot_id}")
def delete_slot(
    slot_id: str,
    user: dict[str, Any] = Depends(require_roles("doctor")),
    conn: sqlite3.Connection = Depends(get_db),
):
    row = conn.execute("SELECT * FROM slots WHERE slot_id = ?", (slot_id,)).fetchone()
    if not row or row["doctor_id"] != user["linked_entity_id"]:
        raise HTTPException(status_code=404, detail="Slot not found for this doctor.")
    if row["is_booked"]:
        raise HTTPException(status_code=409, detail="Cannot delete an already booked slot.")
    conn.execute("DELETE FROM slots WHERE id = ?", (row["id"],))
    audit_actor(conn, user, "slot_deleted", slot_id, "Removed unbooked slot")
    conn.commit()
    return {"deleted": True, "slot_id": slot_id}


@router.post("/notes", status_code=201)
def add_clinical_note(
    body: ClinicalNoteRequest,
    user: dict[str, Any] = Depends(require_roles("doctor")),
    conn: sqlite3.Connection = Depends(get_db),
):
    ensure_patient_access(conn, user, body.patient_id)
    note_id = f"NOTE_{uuid.uuid4().hex[:8].upper()}"
    conn.execute(
        "INSERT INTO clinical_notes (note_id, patient_id, doctor_id, appointment_task_id, note_text) VALUES (?, ?, ?, ?, ?)",
        (note_id, body.patient_id, user["linked_entity_id"], body.appointment_task_id, body.note_text.strip()),
    )
    audit_actor(conn, user, "clinical_note_added", note_id, f"patient={body.patient_id}")
    conn.commit()
    return {"note_id": note_id, "patient_id": body.patient_id, "doctor_id": user["linked_entity_id"], "note_text": body.note_text.strip()}


@router.post("/prescriptions", status_code=201)
def issue_prescription(
    body: PrescriptionCreateRequest,
    user: dict[str, Any] = Depends(require_roles("doctor")),
    conn: sqlite3.Connection = Depends(get_db),
):
    details = json.dumps(
        {
            "strength": body.strength,
            "dosage": body.dosage,
            "frequency": body.frequency,
            "duration": body.duration,
            "warnings": body.warnings,
            "follow_up_date": body.follow_up_date,
            "notes": body.notes,
        }
    )
    ok, msg = submit_doctor_order(
        conn,
        doctor_id=user["linked_entity_id"],
        patient_id=body.patient_id,
        order_type="prescription",
        item=body.item,
        quantity=body.quantity,
        notes=body.notes or details,
    )
    if not ok:
        raise HTTPException(status_code=403, detail=msg)
    task = conn.execute(
        "SELECT * FROM tasks WHERE patient_id = ? AND doctor_id = ? AND type = 'prescription' ORDER BY id DESC LIMIT 1",
        (body.patient_id, user["linked_entity_id"]),
    ).fetchone()
    if task:
        rich_payload = {
            "item": body.item,
            "strength": body.strength,
            "dosage": body.dosage,
            "frequency": body.frequency,
            "duration": body.duration,
            "quantity": body.quantity,
            "notes": body.notes,
            "warnings": body.warnings,
            "follow_up_date": body.follow_up_date,
        }
        conn.execute("UPDATE tasks SET payload = ? WHERE id = ?", (json.dumps(rich_payload), task["id"]))
        conn.execute(
            "INSERT INTO prescription_versions (version_id, task_id, version, doctor_id, patient_id, payload, change_reason) "
            "VALUES (?, ?, 1, ?, ?, ?, 'Initial prescription')",
            (f"PV_{task['task_id']}_1", task["task_id"], user["linked_entity_id"], body.patient_id, json.dumps(rich_payload)),
        )
        conn.commit()
    return {"message": msg, "task_id": task["task_id"] if task else ""}


@router.post("/prescriptions/{task_id}/amend")
def amend_prescription(
    task_id: str,
    body: PrescriptionAmendRequest,
    user: dict[str, Any] = Depends(require_roles("doctor")),
    conn: sqlite3.Connection = Depends(get_db),
):
    task = conn.execute("SELECT * FROM tasks WHERE task_id = ? AND type = 'prescription'", (task_id,)).fetchone()
    if not task:
        raise HTTPException(status_code=404, detail="Prescription not found.")
    if task["doctor_id"] != user["linked_entity_id"]:
        raise HTTPException(status_code=403, detail="Only the issuing doctor can amend this prescription.")

    latest = conn.execute(
        "SELECT COALESCE(MAX(version), 0) FROM prescription_versions WHERE task_id = ?", (task_id,)
    ).fetchone()[0]
    new_ver = latest + 1
    new_payload = {
        "item": body.item,
        "strength": body.strength,
        "dosage": body.dosage,
        "frequency": body.frequency,
        "duration": body.duration,
        "quantity": body.quantity,
        "notes": body.notes,
    }
    conn.execute(
        "INSERT INTO prescription_versions (version_id, task_id, version, doctor_id, patient_id, payload, change_reason) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (f"PV_{task_id}_{new_ver}", task_id, new_ver, user["linked_entity_id"], task["patient_id"], json.dumps(new_payload), body.change_reason),
    )
    conn.execute(
        "UPDATE tasks SET summary = ?, payload = ? WHERE id = ?",
        (f"prescription: {body.item} (v{new_ver})", json.dumps(new_payload), task["id"]),
    )
    audit_actor(conn, user, "prescription_amended", task_id, f"v{new_ver}: {body.change_reason}")
    conn.commit()
    return {"task_id": task_id, "version": new_ver, "change_reason": body.change_reason}


@router.post("/test-orders", status_code=201)
def issue_test_order(
    body: TestOrderCreateRequest,
    user: dict[str, Any] = Depends(require_roles("doctor")),
    conn: sqlite3.Connection = Depends(get_db),
):
    ok, msg = submit_doctor_order(
        conn,
        doctor_id=user["linked_entity_id"],
        patient_id=body.patient_id,
        order_type="test_order",
        item=body.test_name,
        quantity=1,
        notes=body.notes,
    )
    if not ok:
        raise HTTPException(status_code=403, detail=msg)
    task = conn.execute(
        "SELECT * FROM tasks WHERE patient_id = ? AND doctor_id = ? AND type = 'test_order' ORDER BY id DESC LIMIT 1",
        (body.patient_id, user["linked_entity_id"]),
    ).fetchone()
    if body.request_home_collection and task:
        patient = conn.execute("SELECT location FROM patients WHERE patient_id = ?", (body.patient_id,)).fetchone()
        area = patient["location"] if patient else "Mumbai"
        tech = conn.execute(
            "SELECT tech_id FROM technicians WHERE available = 1 AND lower(area) LIKE lower(?) LIMIT 1",
            (f"%{area}%",),
        ).fetchone() or conn.execute("SELECT tech_id FROM technicians WHERE available = 1 LIMIT 1").fetchone()
        if tech:
            conn.execute(
                "INSERT OR REPLACE INTO collection_assignments (task_id, tech_id, status, scheduled_time) VALUES (?, ?, 'assigned', 'Tomorrow 09:00-11:00')",
                (task["task_id"], tech["tech_id"]),
            )
            conn.commit()
    return {"message": msg, "task_id": task["task_id"] if task else ""}


class DoctorReportDemandRequest(BaseModel):
    patient_id: str
    test_name: str = Field(min_length=2, max_length=160)
    reason: str = Field(min_length=4, max_length=500)


@router.post("/reports/request-email")
def request_patient_report_via_email(
    body: DoctorReportDemandRequest,
    user: dict[str, Any] = Depends(require_roles("doctor")),
    conn: sqlite3.Connection = Depends(get_db),
):
    """Allow an assigned treating doctor to demand a patient's lab/medical report via email for verification."""
    ensure_patient_access(conn, user, body.patient_id)
    patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (body.patient_id,)).fetchone()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")
    doctor = conn.execute("SELECT name FROM doctors WHERE doctor_id = ?", (user["linked_entity_id"],)).fetchone()
    doc_name = doctor["name"] if doctor else user.get("name", "Your Treating Doctor")

    from mediconnect.notifications import send_email

    subject = f"Report Verification Request — {body.test_name.strip()}"
    email_body = (
        f"Hello {patient['name']},\n\n"
        f"{doc_name} has requested your medical/lab report for clinical verification:\n\n"
        f"• Requested Report: {body.test_name.strip()}\n"
        f"• Verification Reason: {body.reason.strip()}\n\n"
        "Please upload the report (PDF/JPG/PNG) in your HealSync AI Patient Portal under 'Medical Reports', "
        "or reply to this email with the report details.\n\n"
        "— Doctor | HealSync AI"
    )
    delivery_status = send_email(
        conn,
        recipient=patient["email"],
        subject=subject,
        body=email_body,
        category="report_verification_request",
        sender_role="doctor",
        policy_context={"patient_id": body.patient_id},
    )

    task_id = f"REQ_{uuid.uuid4().hex[:6].upper()}"
    conn.execute(
        "INSERT INTO tasks (task_id, type, status, patient_id, doctor_id, summary, payload) "
        "VALUES (?, 'report_request', 'pending', ?, ?, ?, ?)",
        (
            task_id,
            body.patient_id,
            user["linked_entity_id"],
            f"Doctor requested {body.test_name.strip()} for verification",
            json.dumps({"test_name": body.test_name.strip(), "reason": body.reason.strip()}),
        ),
    )
    audit_actor(
        conn,
        user,
        "doctor_requested_report_email",
        body.patient_id,
        f"test={body.test_name.strip()} status={delivery_status}",
    )
    conn.commit()
    return {
        "task_id": task_id,
        "patient_id": body.patient_id,
        "recipient": patient["email"],
        "delivery_status": delivery_status,
        "message": f"Report verification request sent to {patient['email']} ({delivery_status}).",
    }


@router.post("/reports/{lab_id}/review")
def mark_report_reviewed(
    lab_id: str,
    user: dict[str, Any] = Depends(require_roles("doctor")),
    conn: sqlite3.Connection = Depends(get_db),
):
    lab = conn.execute("SELECT * FROM labs WHERE lab_id = ?", (lab_id,)).fetchone()
    if not lab:
        raise HTTPException(status_code=404, detail="Lab report not found.")
    if lab["treating_doctor_id"] != user["linked_entity_id"]:
        raise HTTPException(status_code=403, detail="Only the treating doctor may review this report.")
    conn.execute("UPDATE report_files SET reviewed_by_doctor = ? WHERE lab_id = ?", (user["linked_entity_id"], lab_id))
    audit_actor(conn, user, "report_reviewed", lab_id, f"Reviewed by {user['linked_entity_id']}")
    conn.commit()
    return {"lab_id": lab_id, "reviewed_by": user["linked_entity_id"]}
