"""Secure expiring audio playback, email action buttons & Admin TTS/voice-reminder monitor."""

from __future__ import annotations

import datetime as dt
import html
import sqlite3
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from mediconnect.voice import init_voice_tables
from mediconnect.voice_reminders import (
    VALID_EVENT_RESPONSES,
    init_voice_reminder_tables,
    record_adherence_event_response,
)

from ..auth import audit_actor, get_db, require_roles
from ..config import VOICE_DIR

router = APIRouter(prefix="/api/voice-reminders", tags=["Email Voice Reminders"])


class VoiceEventRespondRequest(BaseModel):
    medicine: str = Field(min_length=1, max_length=200)
    response: str
    note: str = ""
    scheduled_time: str = ""
    event_id: str = ""


def _is_expired(expires_at: str) -> bool:
    if not expires_at:
        return True
    try:
        expiry = dt.datetime.fromisoformat(expires_at)
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=dt.timezone.utc)
        return expiry <= dt.datetime.now(dt.timezone.utc)
    except ValueError:
        return True


@router.post("/respond")
def respond_to_medication_reminder(
    body: VoiceEventRespondRequest,
    user: dict[str, Any] = Depends(require_roles("patient")),
    conn: sqlite3.Connection = Depends(get_db),
):
    """Authenticated portal endpoint for Taken / Not Taken / Remind Me Later / Need Help."""
    if body.response.strip() not in VALID_EVENT_RESPONSES:
        raise HTTPException(
            status_code=400,
            detail=f"Response must be one of: {', '.join(sorted(VALID_EVENT_RESPONSES))}",
        )
    return record_adherence_event_response(
        conn,
        user["linked_entity_id"],
        body.medicine,
        body.response,
        note=body.note,
        scheduled_time=body.scheduled_time,
        event_id=body.event_id,
        output_dir=VOICE_DIR,
        send_emails=True,
    )


@router.get("/audio/{audio_token}")
def play_secure_voice_audio(
    audio_token: str,
    conn: sqlite3.Connection = Depends(get_db),
):
    """Serve personalized voice reminder audio only via an unexpired, opaque token (no PII in URL)."""
    init_voice_reminder_tables(conn)
    row = conn.execute("SELECT * FROM voice_reminder_events WHERE audio_token = ?", (audio_token,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Invalid audio link.")
    if _is_expired(row["token_expires_at"]):
        raise HTTPException(status_code=410, detail="This voice reminder link has expired.")
    target = Path(row["audio_file"])
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Audio file is no longer available.")
    media = row["audio_mime"] or ("audio/mpeg" if target.suffix.lower() == ".mp3" else "audio/wav")
    return FileResponse(target, media_type=media, filename=f"healsync_reminder{target.suffix}")


@router.get("/action", response_class=HTMLResponse)
def email_action_button(
    token: str = Query(..., min_length=8),
    response: str = Query(...),
    conn: sqlite3.Connection = Depends(get_db),
):
    """Handle Taken / Not Taken / Need Help button clicks from voice reminder emails safely."""
    init_voice_reminder_tables(conn)
    canonical = response.strip()
    if canonical not in {"Taken", "Not Taken", "Need Help"}:
        return HTMLResponse(
            status_code=400,
            content="<h3>Invalid response option.</h3><p>Please use the buttons from your HealSync AI email.</p>",
        )
    row = conn.execute("SELECT * FROM voice_reminder_events WHERE action_token = ?", (token,)).fetchone()
    if not row:
        return HTMLResponse(
            status_code=404,
            content="<h3>Invalid or unrecognized link.</h3><p>No medication record was modified.</p>",
        )
    if _is_expired(row["token_expires_at"]):
        return HTMLResponse(
            status_code=410,
            content="<h3>This link has expired.</h3><p>Please sign in to your HealSync AI Patient Portal to respond.</p>",
        )

    res = record_adherence_event_response(
        conn,
        row["patient_id"],
        row["medicine"],
        canonical,
        note="Recorded via email button",
        event_id=row["event_id"],
        output_dir=VOICE_DIR,
        send_emails=True,
    )
    msg_map = {
        "Taken": "Thank you! Your dose has been marked as Taken and reminders for this event are now stopped.",
        "Not Taken": "Recorded. Your care team keeps this reminder active without generating duplicate voice emails.",
        "Need Help": "Your request for help has been recorded and your treating doctor has been notified for review.",
    }
    heading = html.escape(f"Response Recorded: {canonical}")
    body_text = html.escape(msg_map[canonical])
    return HTMLResponse(
        content=f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8" /><meta name="viewport" content="width=device-width,initial-scale=1" />
<title>HealSync AI — {heading}</title></head>
<body style="font-family:system-ui,-apple-system,sans-serif;background:#f7f6f0;color:#202a27;min-height:100vh;display:grid;place-items:center;padding:24px;">
  <main style="max-width:480px;width:100%;background:#ffffff;border:1px solid #d9e2dc;border-radius:16px;padding:32px;text-align:center;">
    <h1 style="margin:0 0 12px;color:#123b35;font-size:24px;">{heading}</h1>
    <p style="margin:0 0 20px;line-height:1.6;color:#475569;font-size:14px;">{body_text}</p>
    <p style="margin:0;font-size:12px;color:#69736d;">Event Reference: <code>{html.escape(res['event_id'])}</code></p>
  </main>
</body></html>"""
    )


@router.get("/admin/overview")
def admin_voice_reminder_overview(
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    """Admin visibility into voice reminder events, TTS usage, cache hits, failures & API char counts."""
    init_voice_reminder_tables(conn)
    init_voice_tables(conn)
    events = [
        dict(r)
        for r in conn.execute(
            "SELECT event_id, patient_id, medicine, rx_id, scheduled_time, attempt_count, consecutive_missed, "
            "threshold, voice_triggered, status, tts_provider, tts_cache_hit, conversation_id, "
            "token_expires_at, last_response, last_responded_at, updated_at "
            "FROM voice_reminder_events ORDER BY updated_at DESC LIMIT 50"
        ).fetchall()
    ]
    usage = [
        dict(r)
        for r in conn.execute(
            "SELECT id, patient_id, medicine, language, provider, char_count, cache_hit, attempt_number, "
            "status, error_detail, created_at FROM tts_usage_log ORDER BY id DESC LIMIT 50"
        ).fetchall()
    ]
    sarvam_chars = sum(int(u["char_count"]) for u in usage if u["provider"] == "sarvam_bulbul_v2" and u["status"] == "ok")
    cache_hits = sum(1 for u in usage if int(u["cache_hit"]) == 1)
    failures = sum(1 for u in usage if u["status"] == "failed")
    cached_assets = conn.execute("SELECT COUNT(*) FROM audio_assets").fetchone()[0]
    return {
        "summary": {
            "total_events": len(events),
            "voice_sent_events": sum(1 for e in events if int(e["voice_triggered"]) == 1),
            "taken_events": sum(1 for e in events if e["status"] == "taken"),
            "help_requested_events": sum(1 for e in events if e["status"] == "help_requested"),
            "sarvam_chars_billed_approx": sarvam_chars,
            "cache_hits": cache_hits,
            "tts_failures": failures,
            "cached_assets": int(cached_assets),
        },
        "events": events,
        "usage": usage,
    }


@router.post("/admin/cleanup-expired")
def cleanup_expired_voice_links(
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    """Invalidate expired audio/action tokens and prune orphaned uncached files."""
    init_voice_reminder_tables(conn)
    now_iso = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    expired = conn.execute(
        "SELECT event_id FROM voice_reminder_events WHERE token_expires_at != '' AND token_expires_at <= ?",
        (now_iso,),
    ).fetchall()
    for row in expired:
        conn.execute(
            "UPDATE voice_reminder_events SET audio_token = NULL, action_token = NULL WHERE event_id = ?",
            (row["event_id"],),
        )
    audit_actor(conn, user, "voice_tokens_cleaned", f"{len(expired)}_events", "Cleared expired links")
    conn.commit()
    return {"cleared_events": len(expired)}
