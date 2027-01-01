"""Patient portal, smart doctor matching, appointments, reports, and personal history."""

from __future__ import annotations

import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from mediconnect.rules import approve_task, decline_task, validate_proposals

from ..auth import audit_actor, ensure_patient_access, get_current_user, get_db, require_roles
from ..config import UPLOAD_DIR
from ..report_utils import attach_report_files, build_patient_friendly_summary, extract_report_text

router = APIRouter(prefix="/api", tags=["Patients & Appointments"])

ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


class MedicalProfileRequest(BaseModel):
    medical_history: str = ""
    allergies: str = ""
    current_symptoms: str = ""
    blood_group: str = ""


class BookAppointmentRequest(BaseModel):
    slot_id: str
    summary: str = ""


@router.get("/patients/me/dashboard")
def patient_dashboard(
    user: dict[str, Any] = Depends(require_roles("patient")),
    conn: sqlite3.Connection = Depends(get_db),
):
    pid = user["linked_entity_id"]
    patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (pid,)).fetchone()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient profile not found.")
    doctor = conn.execute(
        "SELECT doctor_id, name, specialty, email, location, languages, qualification, opd_schedule FROM doctors WHERE doctor_id = ?",
        (patient["treating_doctor_id"],),
    ).fetchone()
    med_profile = conn.execute("SELECT * FROM medical_profiles WHERE patient_id = ?", (pid,)).fetchone()

    tasks = [
        dict(r)
        for r in conn.execute("SELECT * FROM tasks WHERE patient_id = ? ORDER BY id DESC", (pid,)).fetchall()
    ]
    for t in tasks:
        try:
            t["payload_obj"] = json.loads(t["payload"] or "{}")
        except Exception:
            t["payload_obj"] = {}

    reports = attach_report_files(
        conn,
        [dict(r) for r in conn.execute("SELECT * FROM labs WHERE patient_id = ? ORDER BY id DESC", (pid,)).fetchall()],
    )
    checkins = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM recovery_checkins WHERE patient_id = ? ORDER BY id DESC LIMIT 10", (pid,)
        ).fetchall()
    ]
    adh_logs = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM adherence_logs WHERE patient_id = ? ORDER BY id DESC LIMIT 20", (pid,)
        ).fetchall()
    ]
    yes_count = sum(1 for a in adh_logs if a["response"] == "YES")
    adherence_pct = round((yes_count / len(adh_logs)) * 100, 1) if adh_logs else 0.0

    return {
        "patient": dict(patient),
        "assigned_doctor": dict(doctor) if doctor else None,
        "medical_profile": dict(med_profile) if med_profile else None,
        "appointments": [t for t in tasks if t["type"] == "booking"],
        "prescriptions": [t for t in tasks if t["type"] == "prescription"],
        "orders": [t for t in tasks if t["type"] == "pharmacy_order"],
        "test_orders": [t for t in tasks if t["type"] == "test_order"],
        "reminders": [
            t for t in tasks if t["type"] in {"reminder", "appointment_reminder", "medicine_reminder", "opd_reminder"}
        ],
        "pending_approvals": [t for t in tasks if t["status"] == "awaiting_approval"],
        "reports": reports,
        "recovery_checkins": checkins,
        "adherence_logs": adh_logs,
        "adherence_pct": adherence_pct,
    }


@router.put("/patients/me/medical-profile")
def update_medical_profile(
    body: MedicalProfileRequest,
    user: dict[str, Any] = Depends(require_roles("patient")),
    conn: sqlite3.Connection = Depends(get_db),
):
    pid = user["linked_entity_id"]
    conn.execute(
        "INSERT INTO medical_profiles (patient_id, medical_history, allergies, current_symptoms, blood_group, updated_at) "
        "VALUES (?, ?, ?, ?, ?, datetime('now')) "
        "ON CONFLICT(patient_id) DO UPDATE SET medical_history=excluded.medical_history, "
        "allergies=excluded.allergies, current_symptoms=excluded.current_symptoms, "
        "blood_group=excluded.blood_group, updated_at=datetime('now')",
        (pid, body.medical_history.strip(), body.allergies.strip(), body.current_symptoms.strip(), body.blood_group.strip()),
    )
    audit_actor(conn, user, "medical_profile_updated", pid, "Updated history/allergies/symptoms")
    conn.commit()
    row = conn.execute("SELECT * FROM medical_profiles WHERE patient_id = ?", (pid,)).fetchone()
    return dict(row)


@router.get("/patients/me/history")
def patient_history(
    user: dict[str, Any] = Depends(require_roles("patient")),
    conn: sqlite3.Connection = Depends(get_db),
):
    pid = user["linked_entity_id"]
    uid = user["user_id"]
    rows = conn.execute(
        "SELECT created_at, actor, action, entity, details FROM audit_log "
        "WHERE actor LIKE ? OR entity = ? OR entity = ? ORDER BY id DESC LIMIT 100",
        (f"%{uid}%", pid, uid),
    ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.get("/doctors/match")
def match_doctors(
    specialty: str = Query(default=""),
    location: str = Query(default=""),
    language: str = Query(default=""),
    urgency: str = Query(default="normal"),
    user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    rows = conn.execute(
        "SELECT doctor_id, name, specialty, location, languages, workload, opd_schedule, qualification, bio "
        "FROM doctors WHERE lower(specialty) LIKE lower(?)",
        (f"%{specialty.strip()}%",),
    ).fetchall()
    ranked = []
    for r in rows:
        d = dict(r)
        reasons = []
        score = 0
        if specialty and specialty.strip().lower() in d["specialty"].lower():
            score += 3
            reasons.append("Specialization match")
        if location and location.strip().lower() in d["location"].lower():
            score += 2
            reasons.append(f"Located in {d['location']}")
        if language and language.strip().lower() in d["languages"].lower():
            score += 2
            reasons.append(f"Speaks {language}")
        free_slots = conn.execute(
            "SELECT slot_id, doctor_id, slot_time, visit_type FROM slots WHERE doctor_id = ? AND is_booked = 0 ORDER BY slot_time",
            (d["doctor_id"],),
        ).fetchall()
        if free_slots:
            score += 2 if urgency.lower() == "high" else 1
            reasons.append(f"{len(free_slots)} available slot(s)")
        score -= int(d["workload"])
        d["match_score"] = score
        d["reasons"] = reasons
        d["available_slots"] = [dict(s) for s in free_slots]
        ranked.append(d)
    ranked.sort(key=lambda x: x["match_score"], reverse=True)
    return {"items": ranked}


@router.get("/doctors/{doctor_id}/slots")
def get_doctor_slots(
    doctor_id: str,
    visit_type: str = Query(default=""),
    user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    if visit_type.strip():
        rows = conn.execute(
            "SELECT * FROM slots WHERE doctor_id = ? AND lower(visit_type) = lower(?) AND is_booked = 0 ORDER BY slot_time",
            (doctor_id, visit_type.strip()),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM slots WHERE doctor_id = ? AND is_booked = 0 ORDER BY slot_time",
            (doctor_id,),
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/appointments/book")
def book_appointment(
    body: BookAppointmentRequest,
    user: dict[str, Any] = Depends(require_roles("patient")),
    conn: sqlite3.Connection = Depends(get_db),
):
    pid = user["linked_entity_id"]
    slot = conn.execute("SELECT * FROM slots WHERE slot_id = ?", (body.slot_id.strip(),)).fetchone()
    if not slot:
        raise HTTPException(status_code=404, detail="Appointment slot not found.")
    doc = conn.execute("SELECT name FROM doctors WHERE doctor_id = ?", (slot["doctor_id"],)).fetchone()
    label = body.summary.strip() or (
        f"{'OPD Visit' if slot['visit_type'] == 'opd' else 'Teleconsultation'} with "
        f"{doc['name'] if doc else slot['doctor_id']} on {slot['slot_time']}"
    )
    session_id = f"web_{pid}_{uuid.uuid4().hex[:6]}"
    task_id = f"T{uuid.uuid4().hex[:10].upper()}"
    conn.execute(
        "INSERT INTO tasks (task_id, session_id, patient_id, doctor_id, type, status, summary, payload) "
        "VALUES (?, ?, ?, ?, 'booking', 'proposed', ?, ?)",
        (task_id, session_id, pid, slot["doctor_id"], label, json.dumps({"slot_id": slot["slot_id"]})),
    )
    conn.commit()
    outcomes = validate_proposals(conn, session_id)
    audit_actor(conn, user, "appointment_proposed", task_id, label)
    if not outcomes or not outcomes[0].valid:
        reason = outcomes[0].reason if outcomes else "Validation failed"
        raise HTTPException(status_code=409, detail=reason)
    return {"task_id": task_id, "status": "awaiting_approval", "summary": label, "visit_type": slot["visit_type"]}


@router.post("/appointments/{task_id}/approve")
def approve_appointment_or_order(
    task_id: str,
    user: dict[str, Any] = Depends(require_roles("patient", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    t = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    if not t:
        raise HTTPException(status_code=404, detail="Task not found.")
    if user["role"] == "patient" and t["patient_id"] != user["linked_entity_id"]:
        raise HTTPException(status_code=403, detail="Cannot approve another patient's task.")
    msg = approve_task(conn, task_id)
    if msg.startswith("Approval failed") or msg.startswith("Task "):
        raise HTTPException(status_code=409, detail=msg)
    return {"message": msg, "task_id": task_id}


@router.post("/appointments/{task_id}/decline")
def decline_appointment_or_order(
    task_id: str,
    user: dict[str, Any] = Depends(require_roles("patient", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    t = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    if not t:
        raise HTTPException(status_code=404, detail="Task not found.")
    if user["role"] == "patient" and t["patient_id"] != user["linked_entity_id"]:
        raise HTTPException(status_code=403, detail="Cannot decline another patient's task.")
    return {"message": decline_task(conn, task_id), "task_id": task_id}


@router.get("/reports")
def list_reports(
    patient_id: str = Query(default=""),
    user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    target_pid = user["linked_entity_id"] if user["role"] == "patient" else patient_id
    if target_pid:
        ensure_patient_access(conn, user, target_pid)
        rows = conn.execute("SELECT * FROM labs WHERE patient_id = ? ORDER BY id DESC", (target_pid,)).fetchall()
    elif user["role"] == "admin":
        rows = conn.execute("SELECT * FROM labs ORDER BY id DESC").fetchall()
    elif user["role"] == "doctor":
        rows = conn.execute(
            "SELECT * FROM labs WHERE treating_doctor_id = ? ORDER BY id DESC", (user["linked_entity_id"],)
        ).fetchall()
    elif user["role"] == "lab_tech":
        rows = conn.execute(
            "SELECT DISTINCT l.* FROM labs l "
            "LEFT JOIN tasks t ON t.patient_id = l.patient_id "
            "LEFT JOIN collection_assignments ca ON ca.task_id = t.task_id "
            "LEFT JOIN report_files rf ON rf.lab_id = l.lab_id "
            "WHERE ca.tech_id = ? OR rf.uploaded_by = ? "
            "ORDER BY l.id DESC",
            (user["linked_entity_id"], user["user_id"]),
        ).fetchall()
    else:
        raise HTTPException(status_code=403, detail="Role cannot list lab reports.")

    items = attach_report_files(conn, [dict(r) for r in rows])
    return {"items": items}


@router.post("/reports/upload", status_code=201)
async def upload_report(
    test_name: str = Form(...),
    summary: str = Form(default="Uploaded medical document"),
    patient_id: str = Form(default=""),
    lab_id: str = Form(default=""),
    file: UploadFile = File(...),
    user: dict[str, Any] = Depends(require_roles("patient", "doctor", "lab_tech", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    target_pid = user["linked_entity_id"] if user["role"] == "patient" else patient_id.strip()
    if not target_pid:
        raise HTTPException(status_code=400, detail="patient_id is required.")
    ensure_patient_access(conn, user, target_pid)

    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type '{ext}'. Allowed: PDF, JPG, PNG.")

    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds 10 MB limit.")
    if not content:
        raise HTTPException(status_code=400, detail="Empty file.")

    patient = conn.execute("SELECT treating_doctor_id FROM patients WHERE patient_id = ?", (target_pid,)).fetchone()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    new_lab_id = lab_id.strip() or f"L{uuid.uuid4().hex[:6].upper()}"
    file_id = f"RF_{uuid.uuid4().hex[:8].upper()}"
    safe_name = f"{file_id}{ext}"
    stored_path = (UPLOAD_DIR / safe_name).resolve()
    stored_path.write_bytes(content)

    extracted_text = extract_report_text(stored_path, file.content_type or "")
    patient_summary = build_patient_friendly_summary(test_name.strip(), summary.strip(), extracted_text)

    exists = conn.execute("SELECT 1 FROM labs WHERE lab_id = ?", (new_lab_id,)).fetchone()
    if not exists:
        conn.execute(
            "INSERT INTO labs (lab_id, patient_id, treating_doctor_id, test_name, lab_verified, summary, patient_summary) "
            "VALUES (?, ?, ?, ?, 0, ?, ?)",
            (new_lab_id, target_pid, patient["treating_doctor_id"], test_name.strip(), summary.strip(), patient_summary),
        )
    else:
        conn.execute(
            "UPDATE labs SET patient_summary = ? WHERE lab_id = ?",
            (patient_summary, new_lab_id),
        )

    conn.execute(
        "INSERT INTO report_files (file_id, lab_id, patient_id, stored_path, original_name, mime_type, size_bytes, uploaded_by) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            file_id,
            new_lab_id,
            target_pid,
            str(stored_path),
            Path(file.filename or safe_name).name,
            file.content_type or "application/octet-stream",
            len(content),
            user["user_id"],
        ),
    )
    audit_actor(conn, user, "report_uploaded", new_lab_id, f"patient={target_pid} file={file_id}")
    conn.commit()
    return {
        "lab_id": new_lab_id,
        "file_id": file_id,
        "original_name": Path(file.filename or safe_name).name,
        "size_bytes": len(content),
        "patient_summary": patient_summary,
    }


@router.post("/reports/{lab_id}/summarize")
def summarize_report(
    lab_id: str,
    user: dict[str, Any] = Depends(require_roles("patient", "doctor", "lab_tech", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    lab = conn.execute("SELECT * FROM labs WHERE lab_id = ?", (lab_id,)).fetchone()
    if not lab:
        raise HTTPException(status_code=404, detail="Lab report not found.")
    rf = conn.execute("SELECT * FROM report_files WHERE lab_id = ? ORDER BY id DESC LIMIT 1", (lab_id,)).fetchone()
    if not (user["role"] == "lab_tech" and rf and rf["uploaded_by"] == user["user_id"]):
        ensure_patient_access(conn, user, lab["patient_id"])
    extracted_text = extract_report_text(Path(rf["stored_path"]), rf["mime_type"]) if rf else ""
    patient_summary = build_patient_friendly_summary(lab["test_name"], lab["summary"], extracted_text)
    conn.execute("UPDATE labs SET patient_summary = ? WHERE lab_id = ?", (patient_summary, lab_id))
    audit_actor(conn, user, "report_summarized", lab_id, "Generated plain-language summary")
    conn.commit()
    return {"lab_id": lab_id, "patient_summary": patient_summary}


@router.get("/reports/{lab_id}/download")
def download_report(
    lab_id: str,
    inline: bool = Query(default=False),
    user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    rf = conn.execute(
        "SELECT * FROM report_files WHERE lab_id = ? ORDER BY id DESC LIMIT 1", (lab_id,)
    ).fetchone()
    if not rf:
        raise HTTPException(status_code=404, detail="No file attached to this report.")
    if not (user["role"] == "lab_tech" and rf["uploaded_by"] == user["user_id"]):
        ensure_patient_access(conn, user, rf["patient_id"])
    path = Path(rf["stored_path"])
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Stored file not found.")
    audit_actor(conn, user, "report_accessed", lab_id, f"file={rf['file_id']} inline={inline}")
    return FileResponse(
        path,
        media_type=rf["mime_type"],
        filename=rf["original_name"],
        content_disposition_type="inline" if inline else "attachment",
    )
