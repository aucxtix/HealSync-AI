"""Lab technician portal: availability, assigned home collections, and report verification."""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..auth import audit_actor, get_db, require_roles
from ..report_utils import attach_report_files

router = APIRouter(prefix="/api/lab", tags=["Lab Technician Portal"])


class AvailabilityRequest(BaseModel):
    area: str
    available: bool


class CollectionStatusRequest(BaseModel):
    status: str
    scheduled_time: str | None = None


@router.get("/dashboard")
def lab_dashboard(
    user: dict[str, Any] = Depends(require_roles("lab_tech", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    tech_id = user["linked_entity_id"]
    tech = conn.execute("SELECT * FROM technicians WHERE tech_id = ?", (tech_id,)).fetchone()
    if user["role"] == "admin":
        collections = conn.execute(
            "SELECT ca.*, t.patient_id, t.summary, p.name AS patient_name, p.location "
            "FROM collection_assignments ca JOIN tasks t ON t.task_id = ca.task_id "
            "LEFT JOIN patients p ON p.patient_id = t.patient_id ORDER BY ca.updated_at DESC"
        ).fetchall()
    else:
        collections = conn.execute(
            "SELECT ca.*, t.patient_id, t.summary, p.name AS patient_name, p.location "
            "FROM collection_assignments ca JOIN tasks t ON t.task_id = ca.task_id "
            "LEFT JOIN patients p ON p.patient_id = t.patient_id WHERE ca.tech_id = ? ORDER BY ca.updated_at DESC",
            (tech_id,),
        ).fetchall()
    items = [dict(r) for r in collections]
    if user["role"] == "admin":
        report_rows = conn.execute("SELECT * FROM labs ORDER BY id DESC LIMIT 30").fetchall()
    else:
        report_rows = conn.execute(
            "SELECT DISTINCT l.* FROM labs l "
            "LEFT JOIN tasks t ON t.patient_id = l.patient_id "
            "LEFT JOIN collection_assignments ca ON ca.task_id = t.task_id "
            "LEFT JOIN report_files rf ON rf.lab_id = l.lab_id "
            "WHERE ca.tech_id = ? OR rf.uploaded_by = ? "
            "ORDER BY l.id DESC LIMIT 30",
            (tech_id, user["user_id"]),
        ).fetchall()
    reports = attach_report_files(conn, [dict(r) for r in report_rows])
    return {
        "technician": dict(tech) if tech else None,
        "collections": items,
        "reports": reports,
        "stats": {
            "assigned": len(items),
            "pending": sum(1 for c in items if c["status"] in {"assigned", "accepted"}),
            "completed": sum(1 for c in items if c["status"] == "completed"),
        },
    }


@router.patch("/availability")
def update_availability(
    body: AvailabilityRequest,
    user: dict[str, Any] = Depends(require_roles("lab_tech")),
    conn: sqlite3.Connection = Depends(get_db),
):
    tech_id = user["linked_entity_id"]
    conn.execute(
        "UPDATE technicians SET area = ?, available = ? WHERE tech_id = ?",
        (body.area.strip(), 1 if body.available else 0, tech_id),
    )
    audit_actor(conn, user, "tech_availability_updated", tech_id, f"area={body.area} available={body.available}")
    conn.commit()
    return dict(conn.execute("SELECT * FROM technicians WHERE tech_id = ?", (tech_id,)).fetchone())


@router.get("/collections")
def list_collections(
    user: dict[str, Any] = Depends(require_roles("lab_tech", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    if user["role"] == "admin":
        rows = conn.execute(
            "SELECT ca.*, t.patient_id, t.summary, p.name AS patient_name, p.location "
            "FROM collection_assignments ca JOIN tasks t ON t.task_id = ca.task_id "
            "LEFT JOIN patients p ON p.patient_id = t.patient_id ORDER BY ca.updated_at DESC"
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT ca.*, t.patient_id, t.summary, p.name AS patient_name, p.location "
            "FROM collection_assignments ca JOIN tasks t ON t.task_id = ca.task_id "
            "LEFT JOIN patients p ON p.patient_id = t.patient_id WHERE ca.tech_id = ? ORDER BY ca.updated_at DESC",
            (user["linked_entity_id"],),
        ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.patch("/collections/{task_id}/status")
def update_collection_status(
    task_id: str,
    body: CollectionStatusRequest,
    user: dict[str, Any] = Depends(require_roles("lab_tech", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    valid = {"assigned", "accepted", "sample_collected", "processing", "completed", "cancelled"}
    if body.status not in valid:
        raise HTTPException(status_code=400, detail=f"Invalid status. Choose from: {', '.join(sorted(valid))}")
    row = conn.execute("SELECT * FROM collection_assignments WHERE task_id = ?", (task_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Collection assignment not found.")
    if user["role"] == "lab_tech" and row["tech_id"] != user["linked_entity_id"]:
        raise HTTPException(status_code=403, detail="Not assigned to this technician.")
    if body.scheduled_time is not None:
        conn.execute(
            "UPDATE collection_assignments SET status = ?, scheduled_time = ?, updated_at = datetime('now') WHERE task_id = ?",
            (body.status, body.scheduled_time.strip(), task_id),
        )
    else:
        conn.execute(
            "UPDATE collection_assignments SET status = ?, updated_at = datetime('now') WHERE task_id = ?",
            (body.status, task_id),
        )
    audit_actor(conn, user, "collection_status_updated", task_id, body.status)
    conn.commit()
    return dict(conn.execute("SELECT * FROM collection_assignments WHERE task_id = ?", (task_id,)).fetchone())


@router.post("/reports/{lab_id}/verify")
def verify_report(
    lab_id: str,
    user: dict[str, Any] = Depends(require_roles("lab_tech", "doctor", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    lab = conn.execute("SELECT * FROM labs WHERE lab_id = ?", (lab_id,)).fetchone()
    if not lab:
        raise HTTPException(status_code=404, detail="Lab report not found.")
    conn.execute("UPDATE labs SET lab_verified = 1 WHERE lab_id = ?", (lab_id,))
    audit_actor(conn, user, "lab_report_verified", lab_id, f"Verified by {user['user_id']}")
    conn.commit()
    return {"lab_id": lab_id, "lab_verified": True}
