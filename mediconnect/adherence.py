"""Medication adherence tracking (YES/NO + voice escalation) and recovery check-ins."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from .db import log_audit
from .llm import LocalLLMClient
from .notifications import send_email
from .rules import EMERGENCY_REGEX
from .voice import run_sarvam_voice_demo

CHECKIN_SYSTEM_PROMPT = (
    "Convert the patient's recovery update into JSON with keys: "
    "trend ('Improving'|'Same'|'Worse'), residual_symptom (string), "
    "severity ('Mild'|'Moderate'|'Severe'), follow_up (string). "
    "Do not diagnose or prescribe. Return ONLY valid JSON."
)


def record_adherence_response(
    conn: sqlite3.Connection,
    patient_id: str,
    medicine: str,
    response: str,
    reason: str = "",
) -> dict[str, Any]:
    """Record YES / NO / IGNORE for a medicine reminder and trigger voice escalation on repeated misses."""
    norm = response.strip().upper()
    if norm not in {"YES", "NO", "IGNORE"}:
        raise ValueError("Response must be YES, NO, or IGNORE.")

    escalated = 0
    voice_call_triggered = False

    if norm in {"NO", "IGNORE"}:
        recent = conn.execute(
            "SELECT response FROM adherence_logs WHERE patient_id = ? AND lower(medicine) = lower(?) "
            "ORDER BY id DESC LIMIT 1",
            (patient_id, medicine),
        ).fetchone()
        if recent and recent["response"] in {"NO", "IGNORE"}:
            escalated = 1
            voice_call_triggered = True

    conn.execute(
        "INSERT INTO adherence_logs (patient_id, medicine, response, reason, escalated) VALUES (?, ?, ?, ?, ?)",
        (patient_id, medicine, norm, reason, escalated),
    )
    log_audit(
        conn,
        patient_id,
        f"adherence:{norm.lower()}",
        medicine,
        reason or ("voice_escalation_triggered" if voice_call_triggered else "logged"),
    )

    if voice_call_triggered:
        patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
        doctor = (
            conn.execute("SELECT * FROM doctors WHERE doctor_id = ?", (patient["treating_doctor_id"],)).fetchone()
            if patient
            else None
        )
        lang = patient["language"] if patient else "English"
        log_audit(
            conn,
            "sarvam_voice_agent",
            "voice_escalation_call",
            patient_id,
            f"Multilingual ({lang}) adherence call for {medicine} after repeated {norm}",
        )
        voice_res = run_sarvam_voice_demo(conn, patient_id, medicine)
        if patient and patient["email"]:
            send_email(
                conn,
                patient["email"],
                f"🎙️ HealSync AI: Voice Dose Reminder ({medicine})",
                f"Hello {patient['name']},\n\n"
                f"We noticed missed doses for {medicine}. Please listen to your attached "
                f"HealSync AI ({lang}) voice reminder:\n\n"
                f"\"{voice_res['script']}\"\n\n"
                "Reply YES once taken, or let us know if you are experiencing any discomfort.\n\n"
                "Warm regards,\n"
                "HealSync AI Care Assistant",
                category="adherence_voice_patient",
                attachments=[voice_res["audio_file"], voice_res["transcript_file"]],
            )
        if doctor and doctor["email"]:
            send_email(
                conn,
                doctor["email"],
                f"⚠️ HealSync AI: Repeated Non-Adherence Notice ({patient_id})",
                f"Hello {doctor['name']},\n\n"
                f"Patient {patient['name'] if patient else patient_id} ({patient_id}) has missed/declined "
                f"{medicine} repeatedly.\n\n"
                f"• Status: A multilingual ({lang}) voice reminder has been sent to the patient.\n\n"
                "— HealSync AI Adherence Monitor",
                category="adherence_escalation",
            )

    conn.commit()
    return {
        "patient_id": patient_id,
        "medicine": medicine,
        "response": norm,
        "voice_escalation_triggered": voice_call_triggered,
    }


def _heuristic_checkin(raw_text: str) -> dict[str, str]:
    lower = raw_text.lower()
    if EMERGENCY_REGEX.search(raw_text):
        return {
            "trend": "Worse",
            "residual_symptom": "Red-flag emergency symptoms",
            "severity": "Severe",
            "follow_up": "Immediate emergency escalation & ambulance support",
        }
    if any(w in lower for w in ("worse", "severe", "bad", "unbearable", "high fever")):
        trend = "Worse"
        severity = "Severe" if "severe" in lower or "unbearable" in lower else "Moderate"
        follow_up = "Doctor escalation recommended"
    elif any(w in lower for w in ("better", "improving", "good", "fine")):
        trend = "Improving"
        severity = "Mild"
        follow_up = "Continue monitoring / escalate if red flags appear"
    else:
        trend = "Same"
        severity = "Mild"
        follow_up = "Continue monitoring"

    symptom = "Fever" if "fever" in lower else ("Discomfort" if "discomfort" in lower else "Reported update")
    return {
        "trend": trend,
        "residual_symptom": symptom,
        "severity": severity,
        "follow_up": follow_up,
    }


def submit_recovery_checkin(
    conn: sqlite3.Connection,
    patient_id: str,
    raw_text: str,
    llm: LocalLLMClient | None = None,
) -> dict[str, Any]:
    """Convert unstructured patient check-in into structured observation and escalate if needed."""
    parsed: dict[str, str] | None = None
    if llm is not None:
        try:
            resp = llm.chat(
                [
                    {"role": "system", "content": CHECKIN_SYSTEM_PROMPT},
                    {"role": "user", "content": raw_text},
                ]
            )
            content = (resp["choices"][0]["message"].get("content") or "").strip()
            if content.startswith("```"):
                content = content.strip("`").lstrip("json").strip()
            data = json.loads(content)
            if isinstance(data, dict) and data.get("trend") in {"Improving", "Same", "Worse"}:
                parsed = {
                    "trend": str(data["trend"]),
                    "residual_symptom": str(data.get("residual_symptom", "")),
                    "severity": str(data.get("severity", "Mild")),
                    "follow_up": str(data.get("follow_up", "Continue monitoring")),
                }
        except Exception:
            parsed = None

    structured = parsed or _heuristic_checkin(raw_text)
    conn.execute(
        "INSERT INTO recovery_checkins (patient_id, raw_text, trend, residual_symptom, severity, follow_up) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            patient_id,
            raw_text,
            structured["trend"],
            structured["residual_symptom"],
            structured["severity"],
            structured["follow_up"],
        ),
    )
    log_audit(
        conn,
        patient_id,
        "recovery_checkin",
        patient_id,
        f"trend={structured['trend']} severity={structured['severity']}",
    )

    escalated = False
    if EMERGENCY_REGEX.search(raw_text) or structured["severity"] == "Severe":
        escalated = True
        patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
        log_audit(
            conn,
            "emergency_escalation",
            "ambulance_and_contact_notified",
            patient_id,
            f"Severe/red-flag check-in: {raw_text}",
        )
        if patient and patient["emergency_contact_email"]:
            send_email(
                conn,
                patient["emergency_contact_email"],
                f"URGENT HealSync AI Alert for {patient['name']}",
                f"Emergency escalation triggered for {patient['name']} ({patient_id}).\n"
                f"Update: {raw_text}\nAmbulance/hospital escalation workflow initiated.",
                category="emergency_escalation",
            )

    conn.commit()
    return {**structured, "patient_id": patient_id, "emergency_escalated": escalated}
