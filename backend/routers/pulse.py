"""HealSync Pulse (priority alerts), Continuity Passport (unified timeline), and Care Gap Detection."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from ..auth import audit_actor, ensure_patient_access, get_current_user, get_db

router = APIRouter(prefix="/api/pulse", tags=["HealSync Pulse & Continuity Passport"])

PULSE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS pulse_acknowledgements (
    alert_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    acknowledged_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (alert_id, user_id)
);
"""


def _ensure_pulse_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(PULSE_SCHEMA_SQL)
    conn.commit()


def _build_care_gaps(conn: sqlite3.Connection, patient_id: str | None = None) -> list[dict[str, Any]]:
    """Deterministic Care Gap Detection over real persisted records."""
    gaps: list[dict[str, Any]] = []
    cond = "AND patient_id = ?" if patient_id else ""
    params = (patient_id,) if patient_id else ()

    # 1. Active prescriptions without a corresponding pharmacy_order
    prescs = conn.execute(
        f"SELECT task_id, patient_id, doctor_id, summary FROM tasks WHERE type = 'prescription' AND status = 'active' {cond} ORDER BY id DESC LIMIT 20",
        params,
    ).fetchall()
    for p in prescs:
        fulfilled = conn.execute(
            "SELECT 1 FROM tasks WHERE type = 'pharmacy_order' AND patient_id = ? AND payload LIKE ? LIMIT 1",
            (p["patient_id"], f"%{p['task_id']}%"),
        ).fetchone()
        if not fulfilled:
            gaps.append({
                "gap_id": f"gap_rx_{p['task_id']}",
                "priority": "HIGH",
                "type": "unfulfilled_prescription",
                "patient_id": p["patient_id"],
                "responsible_role": "pharmacist",
                "title": f"Prescription awaiting fulfilment: {p['summary']}",
                "why_it_matters": "Active doctor prescription has no pharmacy order linked yet.",
                "next_action": "Initiate or confirm pharmacy order.",
                "status": "open",
            })

    # 2. Unverified lab reports
    labs = conn.execute(
        f"SELECT lab_id, patient_id, test_name FROM labs WHERE lab_verified = 0 {cond}",
        params,
    ).fetchall()
    for l in labs:
        gaps.append({
            "gap_id": f"gap_lab_{l['lab_id']}",
            "priority": "MEDIUM",
            "type": "unverified_lab_report",
            "patient_id": l["patient_id"],
            "responsible_role": "lab_tech",
            "title": f"Unverified lab report: {l['test_name']} ({l['lab_id']})",
            "why_it_matters": "Reports cannot be shared with the treating doctor until lab-verified.",
            "next_action": "Verify and publish lab report.",
            "status": "open",
        })

    # 3. Unresolved worsening / severe recovery check-ins
    worse = conn.execute(
        f"SELECT id, patient_id, raw_text, severity FROM recovery_checkins WHERE (trend = 'Worse' OR severity = 'Severe') {cond} ORDER BY id DESC LIMIT 10",
        params,
    ).fetchall()
    for w in worse:
        gaps.append({
            "gap_id": f"gap_rec_{w['id']}",
            "priority": "CRITICAL" if w["severity"] == "Severe" else "HIGH",
            "type": "worsening_symptoms",
            "patient_id": w["patient_id"],
            "responsible_role": "doctor",
            "title": f"Worsening recovery update ({w['severity']})",
            "why_it_matters": w["raw_text"][:140],
            "next_action": "Doctor review and follow-up recommended.",
            "status": "open",
        })

    # 4. Delivered pharmacy orders without any adherence response
    orders = conn.execute(
        f"SELECT task_id, patient_id, summary, payload FROM tasks WHERE type = 'pharmacy_order' {cond} ORDER BY id DESC LIMIT 15",
        params,
    ).fetchall()
    for o in orders:
        try:
            pl = json.loads(o["payload"] or "{}")
        except Exception:
            pl = {}
        if pl.get("delivery_status") == "Delivered":
            adh = conn.execute(
                "SELECT 1 FROM adherence_logs WHERE patient_id = ? LIMIT 1",
                (o["patient_id"],),
            ).fetchone()
            if not adh:
                gaps.append({
                    "gap_id": f"gap_adh_{o['task_id']}",
                    "priority": "MEDIUM",
                    "type": "missing_adherence_tracking",
                    "patient_id": o["patient_id"],
                    "responsible_role": "patient",
                    "title": f"Delivered order needs dose confirmation: {o['summary']}",
                    "why_it_matters": "No medication adherence log recorded since delivery.",
                    "next_action": "Confirm YES / NO for your scheduled dose.",
                    "status": "open",
                })

    return gaps


@router.get("/alerts")
def get_pulse_alerts(
    user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    """Return role-scoped HealSync Pulse priority alerts with persistent acknowledgement state."""
    _ensure_pulse_schema(conn)
    role = user["role"]
    uid = user["user_id"]
    pid = user["linked_entity_id"] if role == "patient" else None

    acked = {
        r["alert_id"]
        for r in conn.execute("SELECT alert_id FROM pulse_acknowledgements WHERE user_id = ?", (uid,)).fetchall()
    }

    alerts: list[dict[str, Any]] = []

    # Care gaps (role-scoped)
    for g in _build_care_gaps(conn, pid):
        if role in {"admin", "patient"} or g["responsible_role"] == role or (role == "doctor" and g["priority"] in {"CRITICAL", "HIGH"}):
            alerts.append({
                "alert_id": g["gap_id"],
                "priority": g["priority"],
                "title": g["title"],
                "why": g["why_it_matters"],
                "responsible": g["responsible_role"],
                "status": g["status"],
                "next_action": g["next_action"],
                "acknowledged": g["gap_id"] in acked,
            })

    # Low stock (pharmacist & admin)
    if role in {"pharmacist", "admin"}:
        low = conn.execute("SELECT id, medicine, quantity FROM stock WHERE quantity <= 5 ORDER BY quantity ASC LIMIT 5").fetchall()
        for s in low:
            aid = f"low_stock_{s['id']}"
            alerts.append({
                "alert_id": aid,
                "priority": "HIGH" if s["quantity"] == 0 else "MEDIUM",
                "title": f"{'Out of stock' if s['quantity'] == 0 else 'Low stock'}: {s['medicine']} ({s['quantity']} left)",
                "why": "Inventory threshold breached (<= 5 units).",
                "responsible": "pharmacist",
                "status": "open",
                "next_action": "Restock medicine in Inventory tab.",
                "acknowledged": aid in acked,
            })

    # Emergency requests (admin, doctor, patient own)
    if role in {"admin", "doctor"}:
        ems = conn.execute("SELECT request_id, patient_id, location, status FROM ambulance_requests WHERE status NOT IN ('completed', 'cancelled') ORDER BY id DESC LIMIT 5").fetchall()
    elif role == "patient":
        ems = conn.execute("SELECT request_id, patient_id, location, status FROM ambulance_requests WHERE patient_id = ? AND status NOT IN ('completed', 'cancelled') ORDER BY id DESC LIMIT 5", (pid,)).fetchall()
    else:
        ems = []
    for e in ems:
        aid = f"em_{e['request_id']}"
        alerts.append({
            "alert_id": aid,
            "priority": "CRITICAL",
            "title": f"Emergency Request {e['request_id']} ({e['patient_id']})",
            "why": f"Location: {e['location']} — Status: {e['status']}",
            "responsible": "admin",
            "status": e["status"],
            "next_action": "Call 112 and coordinate manual dispatch.",
            "acknowledged": aid in acked,
        })

    # Failed / escalated tasks (admin)
    if role == "admin":
        fails = conn.execute("SELECT task_id, type, summary, status FROM tasks WHERE status IN ('failed', 'escalated') ORDER BY id DESC LIMIT 5").fetchall()
        for f in fails:
            aid = f"fail_{f['task_id']}"
            alerts.append({
                "alert_id": aid,
                "priority": "HIGH",
                "title": f"Workflow {f['status']}: {f['summary'] or f['type']}",
                "why": f"Task {f['task_id']} requires healing or admin review.",
                "responsible": "admin",
                "status": f["status"],
                "next_action": "Run self-healing cycle or retry task.",
                "acknowledged": aid in acked,
            })

    order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "INFORMATIONAL": 3}
    alerts.sort(key=lambda a: (order.get(a["priority"], 9), 1 if a["acknowledged"] else 0))
    unread = sum(1 for a in alerts if not a["acknowledged"])
    return {"unread_count": unread, "items": alerts}


@router.post("/alerts/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: str,
    user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    """Acknowledge a Pulse alert without resolving the underlying clinical/operational issue."""
    _ensure_pulse_schema(conn)
    conn.execute(
        "INSERT OR IGNORE INTO pulse_acknowledgements (alert_id, user_id) VALUES (?, ?)",
        (alert_id, user["user_id"]),
    )
    audit_actor(conn, user, "pulse_alert_acknowledged", alert_id, "Acknowledged (issue remains open until resolved)")
    conn.commit()
    return {"alert_id": alert_id, "acknowledged": True}


@router.get("/care-gaps")
def get_care_gaps(
    patient_id: str = Query(default=""),
    user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    target_pid = user["linked_entity_id"] if user["role"] == "patient" else (patient_id or None)
    if target_pid:
        ensure_patient_access(conn, user, target_pid)
    gaps = _build_care_gaps(conn, target_pid)
    return {"count": len(gaps), "items": gaps}


@router.get("/passport/{patient_id}")
def get_continuity_passport(
    patient_id: str,
    event_type: str = Query(default=""),
    user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    """Return the unified HealSync Continuity Passport timeline for an authorized patient."""
    ensure_patient_access(conn, user, patient_id)
    patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found.")

    timeline: list[dict[str, Any]] = []

    # Tasks (bookings, prescriptions, pharmacy_orders, test_orders, reminders)
    tasks = conn.execute("SELECT * FROM tasks WHERE patient_id = ? ORDER BY id DESC LIMIT 60", (patient_id,)).fetchall()
    for t in tasks:
        timeline.append({
            "id": t["task_id"],
            "timestamp": t["deadline"] or "Active",
            "event_type": t["type"],
            "title": t["summary"] or t["type"],
            "responsible": t["doctor_id"] or "system",
            "status": t["status"],
            "detail": t["payload"],
            "next_action": "Approve pending item" if t["status"] == "awaiting_approval" else "Monitor status",
        })

    # Lab reports
    labs = conn.execute("SELECT * FROM labs WHERE patient_id = ? ORDER BY id DESC", (patient_id,)).fetchall()
    for l in labs:
        timeline.append({
            "id": l["lab_id"],
            "timestamp": "Lab Record",
            "event_type": "lab_report",
            "title": l["test_name"],
            "responsible": l["treating_doctor_id"],
            "status": "verified" if l["lab_verified"] else "pending",
            "detail": l["summary"],
            "next_action": "Review with doctor" if l["lab_verified"] else "Awaiting lab verification",
        })

    # Adherence logs
    adhs = conn.execute("SELECT * FROM adherence_logs WHERE patient_id = ? ORDER BY id DESC LIMIT 20", (patient_id,)).fetchall()
    for a in adhs:
        timeline.append({
            "id": f"ADH_{a['id']}",
            "timestamp": a["created_at"],
            "event_type": "adherence",
            "title": f"{a['medicine']} — {a['response']}",
            "responsible": patient_id,
            "status": "escalated" if a["escalated"] else a["response"].lower(),
            "detail": a["reason"] or "Dose response recorded",
            "next_action": "Follow voice reminder / consult doctor" if a["escalated"] else "Continue schedule",
        })

    # Recovery check-ins
    chks = conn.execute("SELECT * FROM recovery_checkins WHERE patient_id = ? ORDER BY id DESC LIMIT 20", (patient_id,)).fetchall()
    for c in chks:
        timeline.append({
            "id": f"CHK_{c['id']}",
            "timestamp": c["created_at"],
            "event_type": "recovery",
            "title": f"Recovery: {c['trend']} ({c['severity']})",
            "responsible": patient_id,
            "status": c["trend"].lower(),
            "detail": c["raw_text"],
            "next_action": c["follow_up"],
        })

    # Emergency requests
    ems = conn.execute("SELECT * FROM ambulance_requests WHERE patient_id = ? ORDER BY id DESC", (patient_id,)).fetchall()
    for e in ems:
        timeline.append({
            "id": e["request_id"],
            "timestamp": e["created_at"],
            "event_type": "emergency",
            "title": f"Emergency Request ({e['severity']})",
            "responsible": "emergency_team",
            "status": e["status"],
            "detail": f"{e['location']} — {e['notes']}",
            "next_action": "Call 112 / track manual dispatch",
        })

    if event_type.strip():
        timeline = [item for item in timeline if item["event_type"] == event_type.strip()]

    audit_actor(conn, user, "continuity_passport_viewed", patient_id, f"events={len(timeline)}")
    return {
        "patient": {"patient_id": patient["patient_id"], "name": patient["name"], "treating_doctor_id": patient["treating_doctor_id"]},
        "total_events": len(timeline),
        "items": timeline,
    }
