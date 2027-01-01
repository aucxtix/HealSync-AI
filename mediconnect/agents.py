"""Hierarchical Master Agent and 5 specialized sub-agents for MediConnect AI."""

from __future__ import annotations

import datetime as dt
import json
import random
import sqlite3
import time
from typing import Any

from .adherence import record_adherence_response, submit_recovery_checkin
from .llm import LocalLLMClient, Tool, ToolAgent

MASTER_SYSTEM_PROMPT = (
    "You are HealSync AI (MediConnect), an end-to-end healthcare coordination assistant (demo, all data fake). "
    "You NEVER diagnose, prescribe, recommend medicines or doses, or interpret results; "
    "if asked, say a doctor must advise.\n"
    "Ask for the patient id (e.g. P001) if you do not know it. "
    "Delegate: doctor_agent (smart doctor matching by specialty/location/language, teleconsultation & OPD slots, "
    "propose booking), pharmacy_agent (stock, orders), diagnostic_agent (home sample collection & lab technicians), "
    "report_agent (share lab-verified reports with the treating doctor), followup_agent (schedule email reminders "
    "for appointments, medicines, and OPDs), adherence_agent (log YES/NO medicine adherence and recovery check-ins).\n"
    "Always pass patient_id and the Session ID in the request to each agent. "
    "Prescriptions and test orders come only from doctors via a separate form; never create them yourself.\n"
    "Bookings, orders, collections and report sharing are only PROPOSED by the agents. "
    "After this chat turn the system checks the rules and the patient is asked to approve each valid one. "
    "Never claim something is confirmed. Keep replies short."
)

DOCTOR_SYSTEM_PROMPT = (
    "You are the Doctor Agent. Tools: find_doctors, find_doctor_slots, propose_booking. "
    "You never diagnose, prescribe, suggest medicines or doses, or interpret results. All data is fake demo data. "
    "Use only your tools; never invent ids, slots, stock or reports. "
    "Bookings, orders, collections and report sharing are only PROPOSED by your tools. "
    "The system then checks the rules and the patient approves, so never say something is booked or ordered."
)

PHARMACY_SYSTEM_PROMPT = (
    "You are the Pharmacy Agent. Tools: check_stock, list_doctor_prescriptions, propose_pharmacy_order. "
    "Orders require a doctor prescription from list_doctor_prescriptions; if none exists, say the patient "
    "must get one from their doctor. You never diagnose, prescribe, suggest medicines or doses, or interpret results. "
    "All data is fake demo data. Use only your tools; never invent ids, slots, stock or reports. "
    "Orders are only PROPOSED by your tools; never say something is confirmed."
)

DIAGNOSTIC_SYSTEM_PROMPT = (
    "You are the Diagnostic Agent. Tools: list_doctor_test_orders, propose_sample_collection. "
    "Collection needs a doctor test order; if none exists, say the patient must get one from their doctor. "
    "Ask for address and preferred time if missing. You never diagnose, prescribe, suggest medicines or doses, "
    "or interpret results. All data is fake demo data. Use only your tools. Collections are only PROPOSED."
)

REPORT_SYSTEM_PROMPT = (
    "You are the Report Agent. Tools: list_reports, propose_report_share. "
    "Only lab-verified reports go to the treating doctor. Do not interpret report contents. "
    "You never diagnose, prescribe, suggest medicines or doses, or interpret results. "
    "All data is fake demo data. Use only your tools. Report sharing is only PROPOSED."
)

FOLLOWUP_SYSTEM_PROMPT = (
    "You are the Follow-up & Reminder Agent. Tool: schedule_reminder. "
    "Schedule email reminders for appointments, medicines, OPDs, or general follow-ups "
    "(reminder_type: 'appointment' | 'medicine' | 'opd' | 'followup'). "
    "Convert relative times using the current time given in the request. "
    "Never give medical advice in reminders. Reminders are saved as tasks and emailed when due."
)

ADHERENCE_SYSTEM_PROMPT = (
    "You are the Adherence & Recovery Agent. Tools: record_medicine_adherence, submit_recovery_update. "
    "Use record_medicine_adherence for YES/NO/IGNORE dose responses and submit_recovery_update for "
    "symptom/recovery check-ins. Never diagnose or prescribe."
)


def _new_task_id() -> str:
    return f"T{int(time.time() * 1000)}{random.randint(100, 999)}"


def _rows_json(rows: list[sqlite3.Row]) -> str:
    return json.dumps([dict(r) for r in rows], indent=2)


def _one_hour_later_iso() -> str:
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=1)).isoformat(timespec="seconds")


def build_medi_connect_agent(conn: sqlite3.Connection, llm: LocalLLMClient) -> ToolAgent:
    """Construct the Master Agent wired to the 5 specialized sub-agents."""

    # --- Doctor Agent tools ---
    def find_doctors(specialty: str = "", location: str = "", language: str = "") -> str:
        rows = conn.execute(
            "SELECT doctor_id, name, specialty, location, languages, workload, opd_schedule "
            "FROM doctors WHERE lower(specialty) LIKE lower(?) LIMIT 10",
            (f"%{specialty.strip()}%",),
        ).fetchall()
        ranked = []
        for r in rows:
            d = dict(r)
            score = 0
            if location and location.strip().lower() in d["location"].lower():
                score += 2
            if language and language.strip().lower() in d["languages"].lower():
                score += 2
            score -= int(d["workload"])
            d["match_score"] = score
            ranked.append(d)
        ranked.sort(key=lambda x: x["match_score"], reverse=True)
        return json.dumps(ranked, indent=2)

    def find_doctor_slots(doctor_id: str, visit_type: str = "") -> str:
        if visit_type.strip():
            rows = conn.execute(
                "SELECT slot_id, doctor_id, slot_time, visit_type, is_booked FROM slots "
                "WHERE doctor_id = ? AND lower(visit_type) = lower(?) AND is_booked = 0 LIMIT 10",
                (doctor_id.strip(), visit_type.strip()),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT slot_id, doctor_id, slot_time, visit_type, is_booked FROM slots "
                "WHERE doctor_id = ? AND is_booked = 0 LIMIT 10",
                (doctor_id.strip(),),
            ).fetchall()
        return _rows_json(rows)

    def propose_booking(session_id: str, patient_id: str, slot_id: str, summary: str) -> str:
        task_id = _new_task_id()
        conn.execute(
            "INSERT INTO tasks (task_id, session_id, patient_id, type, status, summary, payload, deadline) "
            "VALUES (?, ?, ?, 'booking', 'proposed', ?, ?, ?)",
            (
                task_id,
                session_id,
                patient_id,
                summary,
                json.dumps({"slot_id": slot_id}),
                _one_hour_later_iso(),
            ),
        )
        conn.commit()
        return json.dumps({"task_id": task_id, "status": "proposed", "summary": summary})

    doctor_agent = ToolAgent(
        name="doctor_agent",
        system_prompt=DOCTOR_SYSTEM_PROMPT,
        llm=llm,
        tools={
            "find_doctors": Tool(
                name="find_doctors",
                description="Smart-rank doctors by specialty, optional location, and optional language.",
                parameters={
                    "type": "object",
                    "properties": {
                        "specialty": {"type": "string"},
                        "location": {"type": "string"},
                        "language": {"type": "string"},
                    },
                    "required": ["specialty"],
                },
                func=find_doctors,
            ),
            "find_doctor_slots": Tool(
                name="find_doctor_slots",
                description="List unbooked teleconsultation or OPD slots for a doctor_id (e.g. D001).",
                parameters={
                    "type": "object",
                    "properties": {
                        "doctor_id": {"type": "string"},
                        "visit_type": {"type": "string", "description": "Optional: 'teleconsultation' or 'opd'"},
                    },
                    "required": ["doctor_id"],
                },
                func=find_doctor_slots,
            ),
            "propose_booking": Tool(
                name="propose_booking",
                description="Propose an appointment booking for a free slot_id.",
                parameters={
                    "type": "object",
                    "properties": {
                        "session_id": {"type": "string"},
                        "patient_id": {"type": "string"},
                        "slot_id": {"type": "string"},
                        "summary": {"type": "string"},
                    },
                    "required": ["session_id", "patient_id", "slot_id", "summary"],
                },
                func=propose_booking,
            ),
        },
    )

    # --- Pharmacy Agent tools ---
    def check_stock(medicine: str) -> str:
        rows = conn.execute(
            "SELECT pharmacy_id, pharmacy_name, medicine, quantity FROM stock "
            "WHERE lower(medicine) LIKE lower(?) AND quantity > 0 LIMIT 10",
            (f"%{medicine.strip()}%",),
        ).fetchall()
        return _rows_json(rows)

    def list_doctor_prescriptions(patient_id: str) -> str:
        rows = conn.execute(
            "SELECT task_id, patient_id, doctor_id, summary, payload, deadline FROM tasks "
            "WHERE patient_id = ? AND type = 'prescription' AND status = 'active' LIMIT 10",
            (patient_id.strip(),),
        ).fetchall()
        return _rows_json(rows)

    def propose_pharmacy_order(
        session_id: str,
        patient_id: str,
        prescription_task_id: str,
        pharmacy_id: str,
        summary: str,
    ) -> str:
        task_id = _new_task_id()
        conn.execute(
            "INSERT INTO tasks (task_id, session_id, patient_id, type, status, summary, payload, deadline) "
            "VALUES (?, ?, ?, 'pharmacy_order', 'proposed', ?, ?, ?)",
            (
                task_id,
                session_id,
                patient_id,
                summary,
                json.dumps(
                    {
                        "prescription_task_id": prescription_task_id,
                        "pharmacy_id": pharmacy_id,
                    }
                ),
                _one_hour_later_iso(),
            ),
        )
        conn.commit()
        return json.dumps({"task_id": task_id, "status": "proposed", "summary": summary})

    pharmacy_agent = ToolAgent(
        name="pharmacy_agent",
        system_prompt=PHARMACY_SYSTEM_PROMPT,
        llm=llm,
        tools={
            "check_stock": Tool(
                name="check_stock",
                description="Check in-stock pharmacies for a medicine name.",
                parameters={
                    "type": "object",
                    "properties": {"medicine": {"type": "string"}},
                    "required": ["medicine"],
                },
                func=check_stock,
            ),
            "list_doctor_prescriptions": Tool(
                name="list_doctor_prescriptions",
                description="List active doctor prescriptions for a patient_id.",
                parameters={
                    "type": "object",
                    "properties": {"patient_id": {"type": "string"}},
                    "required": ["patient_id"],
                },
                func=list_doctor_prescriptions,
            ),
            "propose_pharmacy_order": Tool(
                name="propose_pharmacy_order",
                description="Propose a pharmacy order for an active prescription.",
                parameters={
                    "type": "object",
                    "properties": {
                        "session_id": {"type": "string"},
                        "patient_id": {"type": "string"},
                        "prescription_task_id": {"type": "string"},
                        "pharmacy_id": {"type": "string"},
                        "summary": {"type": "string"},
                    },
                    "required": ["session_id", "patient_id", "prescription_task_id", "pharmacy_id", "summary"],
                },
                func=propose_pharmacy_order,
            ),
        },
    )

    # --- Diagnostic Agent tools ---
    def find_nearest_technician(area: str = "") -> str:
        rows = conn.execute(
            "SELECT tech_id, name, area, available FROM technicians "
            "WHERE available = 1 AND lower(area) LIKE lower(?) LIMIT 5",
            (f"%{area.strip()}%",),
        ).fetchall()
        return _rows_json(rows)

    def list_doctor_test_orders(patient_id: str) -> str:
        rows = conn.execute(
            "SELECT task_id, patient_id, doctor_id, summary, payload, deadline FROM tasks "
            "WHERE patient_id = ? AND type = 'test_order' AND status = 'active' LIMIT 10",
            (patient_id.strip(),),
        ).fetchall()
        return _rows_json(rows)

    def propose_sample_collection(
        session_id: str,
        patient_id: str,
        test_task_id: str,
        address: str,
        preferred_time: str,
        summary: str,
    ) -> str:
        task_id = _new_task_id()
        conn.execute(
            "INSERT INTO tasks (task_id, session_id, patient_id, type, status, summary, payload, deadline) "
            "VALUES (?, ?, ?, 'sample_collection', 'proposed', ?, ?, ?)",
            (
                task_id,
                session_id,
                patient_id,
                summary,
                json.dumps(
                    {
                        "test_task_id": test_task_id,
                        "address": address,
                        "preferred_time": preferred_time,
                    }
                ),
                _one_hour_later_iso(),
            ),
        )
        conn.commit()
        return json.dumps({"task_id": task_id, "status": "proposed", "summary": summary})

    diagnostic_agent = ToolAgent(
        name="diagnostic_agent",
        system_prompt=DIAGNOSTIC_SYSTEM_PROMPT,
        llm=llm,
        tools={
            "find_nearest_technician": Tool(
                name="find_nearest_technician",
                description="Find an available lab technician in the patient's area.",
                parameters={
                    "type": "object",
                    "properties": {"area": {"type": "string"}},
                    "required": [],
                },
                func=find_nearest_technician,
            ),
            "list_doctor_test_orders": Tool(
                name="list_doctor_test_orders",
                description="List active doctor test orders for a patient_id.",
                parameters={
                    "type": "object",
                    "properties": {"patient_id": {"type": "string"}},
                    "required": ["patient_id"],
                },
                func=list_doctor_test_orders,
            ),
            "propose_sample_collection": Tool(
                name="propose_sample_collection",
                description="Propose home sample collection for an active doctor test order.",
                parameters={
                    "type": "object",
                    "properties": {
                        "session_id": {"type": "string"},
                        "patient_id": {"type": "string"},
                        "test_task_id": {"type": "string"},
                        "address": {"type": "string"},
                        "preferred_time": {"type": "string"},
                        "summary": {"type": "string"},
                    },
                    "required": [
                        "session_id",
                        "patient_id",
                        "test_task_id",
                        "address",
                        "preferred_time",
                        "summary",
                    ],
                },
                func=propose_sample_collection,
            ),
        },
    )

    # --- Report Agent tools ---
    def list_reports(patient_id: str) -> str:
        rows = conn.execute(
            "SELECT lab_id, patient_id, treating_doctor_id, test_name, lab_verified, summary "
            "FROM labs WHERE patient_id = ? LIMIT 10",
            (patient_id.strip(),),
        ).fetchall()
        data = []
        for r in rows:
            d = dict(r)
            d["lab_verified"] = bool(d["lab_verified"])
            data.append(d)
        return json.dumps(data, indent=2)

    def propose_report_share(session_id: str, patient_id: str, lab_id: str, summary: str) -> str:
        task_id = _new_task_id()
        conn.execute(
            "INSERT INTO tasks (task_id, session_id, patient_id, type, status, summary, payload, deadline) "
            "VALUES (?, ?, ?, 'report_share', 'proposed', ?, ?, ?)",
            (
                task_id,
                session_id,
                patient_id,
                summary,
                json.dumps({"lab_id": lab_id}),
                _one_hour_later_iso(),
            ),
        )
        conn.commit()
        return json.dumps({"task_id": task_id, "status": "proposed", "summary": summary})

    report_agent = ToolAgent(
        name="report_agent",
        system_prompt=REPORT_SYSTEM_PROMPT,
        llm=llm,
        tools={
            "list_reports": Tool(
                name="list_reports",
                description="List lab reports for a patient_id.",
                parameters={
                    "type": "object",
                    "properties": {"patient_id": {"type": "string"}},
                    "required": ["patient_id"],
                },
                func=list_reports,
            ),
            "propose_report_share": Tool(
                name="propose_report_share",
                description="Propose sharing a lab-verified report with the treating doctor.",
                parameters={
                    "type": "object",
                    "properties": {
                        "session_id": {"type": "string"},
                        "patient_id": {"type": "string"},
                        "lab_id": {"type": "string"},
                        "summary": {"type": "string"},
                    },
                    "required": ["session_id", "patient_id", "lab_id", "summary"],
                },
                func=propose_report_share,
            ),
        },
    )

    # --- Follow-up Agent tool ---
    def schedule_reminder(
        session_id: str,
        patient_id: str,
        message: str,
        remind_at: str,
        reminder_type: str = "followup",
    ) -> str:
        norm_type = reminder_type.strip().lower()
        if norm_type not in {"appointment", "medicine", "opd", "followup"}:
            norm_type = "followup"
        task_type = f"{norm_type}_reminder" if norm_type in {"appointment", "medicine", "opd"} else "reminder"
        task_id = _new_task_id()
        conn.execute(
            "INSERT INTO tasks (task_id, session_id, patient_id, type, status, summary, payload, deadline) "
            "VALUES (?, ?, ?, ?, 'scheduled', ?, ?, ?)",
            (
                task_id,
                session_id,
                patient_id,
                task_type,
                message,
                json.dumps({"reminder_type": norm_type}),
                remind_at,
            ),
        )
        conn.commit()
        return json.dumps(
            {
                "task_id": task_id,
                "type": task_type,
                "status": "scheduled",
                "summary": message,
                "deadline": remind_at,
            }
        )

    followup_agent = ToolAgent(
        name="followup_agent",
        system_prompt=FOLLOWUP_SYSTEM_PROMPT,
        llm=llm,
        tools={
            "schedule_reminder": Tool(
                name="schedule_reminder",
                description="Schedule an email reminder for an appointment, medicine, OPD visit, or follow-up.",
                parameters={
                    "type": "object",
                    "properties": {
                        "session_id": {"type": "string"},
                        "patient_id": {"type": "string"},
                        "message": {"type": "string"},
                        "remind_at": {"type": "string", "description": "ISO 8601 date-time"},
                        "reminder_type": {
                            "type": "string",
                            "description": "One of: appointment, medicine, opd, followup",
                        },
                    },
                    "required": ["session_id", "patient_id", "message", "remind_at"],
                },
                func=schedule_reminder,
            )
        },
    )

    # --- Adherence & Recovery Agent ---
    def record_medicine_adherence(patient_id: str, medicine: str, response: str, reason: str = "") -> str:
        res = record_adherence_response(conn, patient_id, medicine, response, reason)
        return json.dumps(res)

    def submit_recovery_update(patient_id: str, update_text: str) -> str:
        res = submit_recovery_checkin(conn, patient_id, update_text, llm=llm)
        return json.dumps(res)

    adherence_agent = ToolAgent(
        name="adherence_agent",
        system_prompt=ADHERENCE_SYSTEM_PROMPT,
        llm=llm,
        tools={
            "record_medicine_adherence": Tool(
                name="record_medicine_adherence",
                description="Log patient YES/NO/IGNORE response for a scheduled medicine dose.",
                parameters={
                    "type": "object",
                    "properties": {
                        "patient_id": {"type": "string"},
                        "medicine": {"type": "string"},
                        "response": {"type": "string", "description": "YES, NO, or IGNORE"},
                        "reason": {"type": "string"},
                    },
                    "required": ["patient_id", "medicine", "response"],
                },
                func=record_medicine_adherence,
            ),
            "submit_recovery_update": Tool(
                name="submit_recovery_update",
                description="Structure a patient's recovery check-in and escalate if severe.",
                parameters={
                    "type": "object",
                    "properties": {
                        "patient_id": {"type": "string"},
                        "update_text": {"type": "string"},
                    },
                    "required": ["patient_id", "update_text"],
                },
                func=submit_recovery_update,
            ),
        },
    )

    def _delegate(sub: ToolAgent) -> Any:
        def _fn(request: Any = "", **kwargs: Any) -> str:
            parts: list[str] = []
            if isinstance(request, dict):
                parts.extend(f"{k}: {v}" for k, v in request.items() if v not in ("", None))
            elif request not in ("", None):
                parts.append(str(request))
            for k, v in kwargs.items():
                if v not in ("", None):
                    parts.append(f"{k}: {v}")
            return sub.run("\n".join(parts) if parts else "Handle request")

        return _fn

    master_tools = {
        "doctor_agent": Tool(
            name="doctor_agent",
            description=(
                "Finds doctors by specialty and proposes an appointment booking for a free slot. "
                "Input: request with patient_id, session_id and the specialty or chosen slot."
            ),
            parameters={
                "type": "object",
                "properties": {"request": {"type": "string"}},
                "required": ["request"],
            },
            func=_delegate(doctor_agent),
        ),
        "pharmacy_agent": Tool(
            name="pharmacy_agent",
            description=(
                "Checks medicine stock and proposes a pharmacy order for a doctor-issued prescription. "
                "Input: request with patient_id, session_id and medicine/pharmacy."
            ),
            parameters={
                "type": "object",
                "properties": {"request": {"type": "string"}},
                "required": ["request"],
            },
            func=_delegate(pharmacy_agent),
        ),
        "diagnostic_agent": Tool(
            name="diagnostic_agent",
            description=(
                "Proposes home sample collection for a doctor-issued test order. "
                "Input: request with patient_id, session_id, address and preferred time."
            ),
            parameters={
                "type": "object",
                "properties": {"request": {"type": "string"}},
                "required": ["request"],
            },
            func=_delegate(diagnostic_agent),
        ),
        "report_agent": Tool(
            name="report_agent",
            description=(
                "Proposes sharing a lab-verified report with the treating doctor. "
                "Input: request with patient_id, session_id and which report."
            ),
            parameters={
                "type": "object",
                "properties": {"request": {"type": "string"}},
                "required": ["request"],
            },
            func=_delegate(report_agent),
        ),
        "followup_agent": Tool(
            name="followup_agent",
            description=(
                "Schedules email reminders for appointments, medicines, OPDs, and follow-ups. "
                "Input: request with patient_id, session_id, reminder_type, reminder text and time."
            ),
            parameters={
                "type": "object",
                "properties": {"request": {"type": "string"}},
                "required": ["request"],
            },
            func=_delegate(followup_agent),
        ),
        "adherence_agent": Tool(
            name="adherence_agent",
            description=(
                "Logs medicine adherence (YES/NO/IGNORE) and recovery check-ins. "
                "Input: request with patient_id and medicine response or recovery update."
            ),
            parameters={
                "type": "object",
                "properties": {"request": {"type": "string"}},
                "required": ["request"],
            },
            func=_delegate(adherence_agent),
        ),
    }

    return ToolAgent(
        name="master_agent",
        system_prompt=MASTER_SYSTEM_PROMPT,
        llm=llm,
        tools=master_tools,
        memory_window=10,
    )
