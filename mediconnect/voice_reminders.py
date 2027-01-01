"""Cost-efficient email-based voice medication reminder engine with exact-once threshold triggers."""

from __future__ import annotations

import datetime as dt
import html
import os
import secrets
import sqlite3
import urllib.parse
import uuid
from typing import Any

from .db import log_audit
from .notifications import send_email
from .voice import init_voice_tables, run_sarvam_voice_demo

VALID_EVENT_RESPONSES = {"Taken", "Not Taken", "Remind Me Later", "Need Help"}


def init_voice_reminder_tables(conn: sqlite3.Connection) -> None:
    init_voice_tables(conn)
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS voice_reminder_events (
            event_id TEXT PRIMARY KEY,
            patient_id TEXT NOT NULL,
            medicine TEXT NOT NULL,
            rx_id TEXT NOT NULL DEFAULT '',
            scheduled_time TEXT NOT NULL DEFAULT '',
            attempt_count INTEGER NOT NULL DEFAULT 0,
            consecutive_missed INTEGER NOT NULL DEFAULT 0,
            threshold INTEGER NOT NULL DEFAULT 2,
            voice_triggered INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'active',
            audio_token TEXT UNIQUE,
            action_token TEXT UNIQUE,
            audio_file TEXT NOT NULL DEFAULT '',
            audio_mime TEXT NOT NULL DEFAULT 'audio/mpeg',
            tts_provider TEXT NOT NULL DEFAULT '',
            tts_cache_hit INTEGER NOT NULL DEFAULT 0,
            conversation_id TEXT NOT NULL DEFAULT '',
            token_expires_at TEXT NOT NULL DEFAULT '',
            last_response TEXT NOT NULL DEFAULT '',
            last_responded_at TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE INDEX IF NOT EXISTS idx_vre_patient_med ON voice_reminder_events(patient_id, medicine, status);
        """
    )
    conn.commit()


def _threshold() -> int:
    try:
        return max(1, int(os.environ.get("VOICE_REMINDER_THRESHOLD", "2")))
    except ValueError:
        return 2


def _link_ttl_hours() -> int:
    try:
        return max(1, min(int(os.environ.get("VOICE_LINK_TTL_HOURS", "48")), 168))
    except ValueError:
        return 48


def _public_base_url() -> str:
    return (os.environ.get("PUBLIC_API_BASE_URL") or "http://127.0.0.1:8000").rstrip("/")


def _verify_medicine_from_rx(conn: sqlite3.Connection, patient_id: str, requested_medicine: str) -> tuple[str, str]:
    """Validate medication reference against stored prescriptions without fabricating dosage/instructions."""
    clean = requested_medicine.strip()
    if conn.execute("SELECT 1 FROM sqlite_master WHERE name='prescription_consents'").fetchone():
        row = conn.execute(
            "SELECT rx_id, medicines_summary FROM prescription_consents "
            "WHERE patient_id = ? AND lower(medicines_summary) LIKE lower(?) ORDER BY id DESC LIMIT 1",
            (patient_id, f"%{clean}%"),
        ).fetchone()
        if row:
            return row["rx_id"], clean
    task = conn.execute(
        "SELECT task_id FROM tasks WHERE patient_id = ? AND type = 'prescription' "
        "AND lower(summary) LIKE lower(?) ORDER BY id DESC LIMIT 1",
        (patient_id, f"%{clean}%"),
    ).fetchone()
    if task:
        return task["task_id"], clean
    return "", clean


def _get_or_create_active_event(
    conn: sqlite3.Connection,
    patient_id: str,
    medicine: str,
    scheduled_time: str = "",
    rx_id: str = "",
) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM voice_reminder_events "
        "WHERE patient_id = ? AND lower(medicine) = lower(?) AND status IN ('active', 'voice_sent', 'help_requested') "
        "ORDER BY created_at DESC LIMIT 1",
        (patient_id, medicine.strip()),
    ).fetchone()
    if row:
        return row
    event_id = f"VRE-{uuid.uuid4().hex[:10].upper()}"
    now_iso = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    resolved_rx, clean_med = _verify_medicine_from_rx(conn, patient_id, medicine)
    conn.execute(
        """
        INSERT INTO voice_reminder_events (
            event_id, patient_id, medicine, rx_id, scheduled_time, threshold, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (event_id, patient_id, clean_med, rx_id or resolved_rx, scheduled_time or now_iso, _threshold(), now_iso, now_iso),
    )
    return conn.execute("SELECT * FROM voice_reminder_events WHERE event_id = ?", (event_id,)).fetchone()


def _build_voice_email_bodies(
    patient_name: str,
    medicine: str,
    language: str,
    script: str,
    audio_url: str,
    action_base: str,
    action_token: str,
) -> tuple[str, str]:
    """Build accessible plain-text & HTML email (buttons + secure playback link; NO inline HTML <audio> dependency)."""
    def _btn_url(resp: str) -> str:
        return f"{action_base}?token={urllib.parse.quote(action_token)}&response={urllib.parse.quote(resp)}"

    taken_url = _btn_url("Taken")
    not_taken_url = _btn_url("Not Taken")
    help_url = _btn_url("Need Help")

    plain = (
        f"Hello {patient_name},\n\n"
        f"We noticed consecutive missed reminders for your prescribed medication ({medicine}).\n"
        f"We have attached your personalized HealSync AI ({language}) voice reminder.\n"
        f"You can also play it securely here (link expires automatically):\n{audio_url}\n\n"
        f"Voice Transcript:\n\"{script}\"\n\n"
        "Quick Actions:\n"
        f"• Taken: {taken_url}\n"
        f"• Not Taken: {not_taken_url}\n"
        f"• Need Help: {help_url}\n\n"
        "Or simply reply directly to this email with any instructions or questions for your care team.\n\n"
        "Note: This email delivers a personalized audio reminder without placing an automated phone call.\n"
        "— HealSync AI Adherence Assistant"
    )

    esc_name = html.escape(patient_name)
    esc_med = html.escape(medicine)
    esc_lang = html.escape(language)
    esc_script = html.escape(script)
    esc_audio = html.escape(audio_url, quote=True)

    html_body = f"""<!DOCTYPE html>
<html>
<body style="font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:#f7f6f0;color:#202a27;padding:24px;">
  <div style="max-width:560px;margin:0 auto;background:#ffffff;border:1px solid #d9e2dc;border-radius:16px;padding:28px;">
    <h2 style="margin:0 0 8px;color:#123b35;">Personal Medication Voice Reminder</h2>
    <p style="margin:0 0 16px;font-size:14px;line-height:1.6;">
      Hello <strong>{esc_name}</strong>, we noticed repeated missed reminders for your prescribed medication
      <strong>{esc_med}</strong>. Your personalized <strong>{esc_lang}</strong> audio reminder is attached
      to this email as an audio file.
    </p>
    <p style="margin:0 0 16px;">
      <a href="{esc_audio}" style="display:inline-block;background:#1b3b6f;color:#ffffff;text-decoration:none;padding:10px 18px;border-radius:10px;font-size:13px;font-weight:700;">
        Listen via Secure Link
      </a>
    </p>
    <blockquote style="margin:0 0 20px;padding:12px 16px;background:#f1f5f3;border-left:4px solid #2e8b67;border-radius:8px;font-size:13px;line-height:1.5;">
      &ldquo;{esc_script}&rdquo;
    </blockquote>
    <p style="font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:#5b6762;margin:0 0 10px;">
      Confirm Your Response
    </p>
    <div style="margin-bottom:20px;">
      <a href="{html.escape(taken_url, quote=True)}" style="display:inline-block;background:#2e8b67;color:#ffffff;text-decoration:none;padding:10px 16px;border-radius:8px;font-size:13px;font-weight:700;margin-right:8px;margin-bottom:8px;">Taken</a>
      <a href="{html.escape(not_taken_url, quote=True)}" style="display:inline-block;background:#d69b42;color:#ffffff;text-decoration:none;padding:10px 16px;border-radius:8px;font-size:13px;font-weight:700;margin-right:8px;margin-bottom:8px;">Not Taken</a>
      <a href="{html.escape(help_url, quote=True)}" style="display:inline-block;background:#c74747;color:#ffffff;text-decoration:none;padding:10px 16px;border-radius:8px;font-size:13px;font-weight:700;margin-bottom:8px;">Need Help</a>
    </div>
    <p style="margin:0;font-size:12px;color:#69736d;line-height:1.5;">
      You can also reply directly to this email with custom instructions or questions for your doctor.
      HealSync AI delivers reminders by email rather than automated phone calls.
    </p>
  </div>
</body>
</html>"""
    return plain, html_body


def record_adherence_event_response(
    conn: sqlite3.Connection,
    patient_id: str,
    medicine: str,
    response: str,
    *,
    note: str = "",
    scheduled_time: str = "",
    event_id: str = "",
    output_dir: str | Path = "voice_demos",
    send_emails: bool = True,
) -> dict[str, Any]:
    """Track Taken / Not Taken / Remind Me Later / Need Help and trigger exact-once Sarvam email voice reminder."""
    init_voice_reminder_tables(conn)
    canonical = response.strip()
    if canonical not in VALID_EVENT_RESPONSES:
        raise ValueError(f"Invalid response '{canonical}'. Expected one of: {sorted(VALID_EVENT_RESPONSES)}")

    now_dt = dt.datetime.now(dt.timezone.utc)
    now_iso = now_dt.isoformat(timespec="seconds")

    if event_id:
        event = conn.execute("SELECT * FROM voice_reminder_events WHERE event_id = ?", (event_id,)).fetchone()
        if not event or event["patient_id"] != patient_id:
            raise ValueError("Reminder event not found for this patient.")
    else:
        event = _get_or_create_active_event(conn, patient_id, medicine, scheduled_time=scheduled_time)

    # Ignore duplicate state transitions cleanly once already marked Taken
    if event["status"] == "taken" and canonical == "Taken":
        return {
            "event_id": event["event_id"],
            "patient_id": patient_id,
            "medicine": event["medicine"],
            "response": canonical,
            "status": "taken",
            "attempt_count": event["attempt_count"],
            "consecutive_missed": event["consecutive_missed"],
            "voice_triggered": bool(event["voice_triggered"]),
            "voice_triggered_now": False,
            "duplicate": True,
        }

    attempt_count = int(event["attempt_count"]) + 1
    if canonical == "Taken":
        consecutive_missed = 0
        next_status = "taken"
    elif canonical == "Not Taken":
        consecutive_missed = int(event["consecutive_missed"]) + 1
        next_status = event["status"]
    elif canonical == "Need Help":
        consecutive_missed = int(event["consecutive_missed"])
        next_status = "help_requested"
    else:  # Remind Me Later
        consecutive_missed = int(event["consecutive_missed"])
        next_status = event["status"]

    # Record in reminder_responses (continuity) and adherence_logs (legacy analytics)
    legacy_resp = "YES" if canonical == "Taken" else ("NO" if canonical == "Not Taken" else "IGNORE")
    if conn.execute("SELECT 1 FROM sqlite_master WHERE name='reminder_responses'").fetchone():
        conn.execute(
            "INSERT INTO reminder_responses (reminder_id, patient_id, medicine, response, note, responded_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (event["event_id"], patient_id, event["medicine"], canonical, note, now_iso),
        )
    conn.execute(
        "INSERT INTO adherence_logs (patient_id, medicine, response, reason, escalated) VALUES (?, ?, ?, ?, ?)",
        (patient_id, event["medicine"], legacy_resp, note or canonical, 1 if consecutive_missed >= event["threshold"] else 0),
    )

    conn.execute(
        """
        UPDATE voice_reminder_events
        SET attempt_count = ?, consecutive_missed = ?, status = ?, last_response = ?,
            last_responded_at = ?, updated_at = ?
        WHERE event_id = ?
        """,
        (attempt_count, consecutive_missed, next_status, canonical, now_iso, now_iso, event["event_id"]),
    )
    log_audit(
        conn,
        patient_id,
        f"voice_reminder:{canonical.lower().replace(' ', '_')}",
        event["event_id"],
        f"med={event['medicine']} missed={consecutive_missed}/{event['threshold']}",
    )
    conn.commit()

    # Exact-once voice reminder trigger when consecutive Not Taken reaches threshold
    voice_triggered_now = False
    delivery_status = ""
    tts_info: dict[str, Any] | None = None
    audio_token = event["audio_token"] or ""
    if canonical == "Not Taken" and consecutive_missed >= int(event["threshold"]) and not int(event["voice_triggered"]):
        # Atomic conditional claim prevents duplicate TTS calls from simultaneous clicks
        claimed = conn.execute(
            "UPDATE voice_reminder_events SET voice_triggered = 1, status = 'voice_sent', updated_at = ? "
            "WHERE event_id = ? AND voice_triggered = 0",
            (now_iso, event["event_id"]),
        ).rowcount
        conn.commit()
        if claimed == 1:
            voice_triggered_now = True
            patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
            doctor = (
                conn.execute("SELECT * FROM doctors WHERE doctor_id = ?", (patient["treating_doctor_id"],)).fetchone()
                if patient
                else None
            )
            tts_info = run_sarvam_voice_demo(conn, patient_id, event["medicine"], output_dir=output_dir, use_cache=True)
            audio_token = secrets.token_urlsafe(24)
            action_token = secrets.token_urlsafe(24)
            expires_iso = (now_dt + dt.timedelta(hours=_link_ttl_hours())).isoformat(timespec="seconds")

            conn.execute(
                """
                UPDATE voice_reminder_events
                SET audio_token = ?, action_token = ?, audio_file = ?, audio_mime = ?,
                    tts_provider = ?, tts_cache_hit = ?, token_expires_at = ?, updated_at = ?
                WHERE event_id = ?
                """,
                (
                    audio_token,
                    action_token,
                    tts_info["audio_file"],
                    tts_info["mime_type"],
                    tts_info["provider"],
                    1 if tts_info.get("cache_hit") else 0,
                    expires_iso,
                    now_iso,
                    event["event_id"],
                ),
            )
            conn.commit()

            if send_emails and patient and patient["email"]:
                base = _public_base_url()
                audio_url = f"{base}/api/voice-reminders/audio/{audio_token}"
                action_base = f"{base}/api/voice-reminders/action"
                plain_body, html_body = _build_voice_email_bodies(
                    patient["name"],
                    event["medicine"],
                    tts_info["language"],
                    tts_info["script"],
                    audio_url,
                    action_base,
                    action_token,
                )
                from .email_conversations import create_conversation

                conv_id = create_conversation(
                    conn,
                    patient["email"],
                    "adherence_voice_patient",
                    workflow_id=event["event_id"],
                    request_version=action_token,
                )
                conn.execute(
                    "UPDATE voice_reminder_events SET conversation_id = ? WHERE event_id = ?",
                    (conv_id, event["event_id"]),
                )
                conn.commit()

                # Privacy: no sensitive medication name or dosage in the subject line!
                delivery_status = send_email(
                    conn,
                    patient["email"],
                    "Your Personal Medication Voice Reminder – HealSync AI",
                    plain_body,
                    category="adherence_voice_patient",
                    attachments=[tts_info["audio_file"]],
                    conversation_id=conv_id,
                    workflow_id=event["event_id"],
                    idempotency_key=f"voice-reminder:{event['event_id']}",
                    html_body=html_body,
                )
            if send_emails and doctor and doctor["email"]:
                send_email(
                    conn,
                    doctor["email"],
                    f"HealSync AI: Repeated Missed Medication Notice ({patient_id})",
                    f"Hello {doctor['name']},\n\n"
                    f"Patient {patient['name'] if patient else patient_id} ({patient_id}) has recorded "
                    f"{consecutive_missed} consecutive 'Not Taken' responses for {event['medicine']}.\n"
                    "A personalized email voice reminder has been delivered to the patient (no automated phone call).\n\n"
                    "— HealSync AI Adherence Monitor",
                    category="adherence_escalation",
                    idempotency_key=f"voice-doc-notice:{event['event_id']}",
                )

    elif canonical == "Need Help" and send_emails:
        patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
        doctor = (
            conn.execute("SELECT * FROM doctors WHERE doctor_id = ?", (patient["treating_doctor_id"],)).fetchone()
            if patient
            else None
        )
        if doctor and doctor["email"]:
            send_email(
                conn,
                doctor["email"],
                f"HealSync AI: Patient Requested Medication Help ({patient_id})",
                f"Hello {doctor['name']},\n\n"
                f"Patient {patient['name'] if patient else patient_id} ({patient_id}) selected 'Need Help' "
                f"for {event['medicine']}.\nNote: {note or 'No note provided.'}\n\n"
                "— HealSync AI Adherence Monitor",
                category="adherence_help_request",
            )

    refreshed = conn.execute("SELECT * FROM voice_reminder_events WHERE event_id = ?", (event["event_id"],)).fetchone()
    return {
        "event_id": refreshed["event_id"],
        "patient_id": patient_id,
        "medicine": refreshed["medicine"],
        "response": canonical,
        "status": refreshed["status"],
        "attempt_count": refreshed["attempt_count"],
        "consecutive_missed": refreshed["consecutive_missed"],
        "threshold": refreshed["threshold"],
        "voice_triggered": bool(refreshed["voice_triggered"]),
        "voice_triggered_now": voice_triggered_now,
        "delivery_status": delivery_status,
        "audio_token": audio_token if voice_triggered_now else "",
        "tts": tts_info,
        "duplicate": False,
    }
