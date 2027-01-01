"""Tests for cost-efficient email-based voice medication reminders and two-way email integration."""
from __future__ import annotations

import datetime as dt
import os
import sys
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app import app  # noqa: E402
from backend.schema import init_platform_db  # noqa: E402
from mediconnect.inbox import ingest_raw_email, process_inbound_email  # noqa: E402
from mediconnect.notifications import send_email  # noqa: E402
from mediconnect.voice import build_voice_script, run_sarvam_voice_demo  # noqa: E402
from mediconnect.voice_reminders import record_adherence_event_response  # noqa: E402


def _setup_env(tmp_path: Path):
    db_path = tmp_path / "test_voice_email.db"
    os.environ["HEALSYNC_DB_PATH"] = str(db_path)
    os.environ["SMTP_HOST"] = ""  # Log locally instead of sending real SMTP in automated tests
    os.environ["SARVAM_API_KEY"] = ""  # Force deterministic fallback / mock in tests
    import backend.config as cfg
    import backend.auth as auth_mod

    cfg.DB_PATH = db_path
    auth_mod.DB_PATH = db_path
    conn = init_platform_db(db_path, seed_demo=True)
    return conn, TestClient(app), tmp_path / "voice_out"


def test_two_consecutive_not_taken_triggers_voice_once_and_taken_stops(tmp_path: Path):
    conn, client, out_dir = _setup_env(tmp_path)
    try:
        # 1st Not Taken -> below threshold (2), no voice triggered
        r1 = record_adherence_event_response(
            conn, "P001", "Metformin 500mg", "Not Taken", output_dir=out_dir, send_emails=True
        )
        assert r1["consecutive_missed"] == 1
        assert r1["voice_triggered"] is False
        assert r1["voice_triggered_now"] is False

        # 2nd consecutive Not Taken -> triggers exact-once voice email
        r2 = record_adherence_event_response(
            conn, "P001", "Metformin 500mg", "Not Taken", output_dir=out_dir, send_emails=True
        )
        assert r2["consecutive_missed"] == 2
        assert r2["voice_triggered"] is True
        assert r2["voice_triggered_now"] is True
        audio_token = r2["audio_token"]
        assert audio_token

        # Subject must NOT expose medication name for privacy
        outbox_row = conn.execute(
            "SELECT subject, body, html_body FROM email_outbox WHERE category='adherence_voice_patient' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert outbox_row is not None
        assert outbox_row["subject"].startswith("Your Personal Medication Voice Reminder")
        assert "Metformin" not in outbox_row["subject"]
        assert "Taken" in outbox_row["html_body"]
        assert "Not Taken" in outbox_row["html_body"]
        assert "Need Help" in outbox_row["html_body"]

        # 3rd Not Taken -> does NOT trigger duplicate voice generation
        r3 = record_adherence_event_response(
            conn, "P001", "Metformin 500mg", "Not Taken", output_dir=out_dir, send_emails=True
        )
        assert r3["voice_triggered"] is True
        assert r3["voice_triggered_now"] is False

        # Secure audio link: invalid -> 404, valid -> 200
        assert client.get("/api/voice-reminders/audio/invalid-token").status_code == 404
        ok_audio = client.get(f"/api/voice-reminders/audio/{audio_token}")
        assert ok_audio.status_code == 200
        assert len(ok_audio.content) > 0

        # Patient clicks Taken -> stops further reminders, duplicate Taken is idempotent
        ev = conn.execute("SELECT action_token FROM voice_reminder_events WHERE event_id=?", (r2["event_id"],)).fetchone()
        act = client.get(f"/api/voice-reminders/action?token={ev['action_token']}&response=Taken")
        assert act.status_code == 200
        assert "Taken" in act.text

        dup = record_adherence_event_response(
            conn, "P001", "Metformin 500mg", "Taken", event_id=r2["event_id"], output_dir=out_dir
        )
        assert dup["duplicate"] is True

        # Expired token -> 410 Gone
        past = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=2)).isoformat()
        conn.execute("UPDATE voice_reminder_events SET token_expires_at=? WHERE event_id=?", (past, r2["event_id"]))
        conn.commit()
        assert client.get(f"/api/voice-reminders/audio/{audio_token}").status_code == 410
    finally:
        conn.close()


def test_multilingual_scripts_and_sha256_cache(tmp_path: Path):
    conn, _, out_dir = _setup_env(tmp_path)
    try:
        for lang in ("Hindi", "English", "Gujarati"):
            norm, script = build_voice_script("Aarav", "Paracetamol", lang)
            assert norm == lang
            assert "Aarav" in script
            assert "Paracetamol" in script

        # Verify cache hit avoids re-calling TTS provider
        with patch("mediconnect.voice._synthesize_edge_tts", return_value=True) as mock_tts:
            def _fake_save(script, language, out_mp3):
                Path(out_mp3).write_bytes(b"ID3fake-mp3-data")
                return True
            mock_tts.side_effect = _fake_save

            first = run_sarvam_voice_demo(conn, "P001", "Aspirin", output_dir=out_dir, use_cache=True)
            second = run_sarvam_voice_demo(conn, "P001", "Aspirin", output_dir=out_dir, use_cache=True)
            assert first["cache_hit"] is False
            assert second["cache_hit"] is True
            assert mock_tts.call_count == 1
    finally:
        conn.close()


def test_two_way_email_threading_sanitization_and_unknown_sender(tmp_path: Path):
    conn, _, _ = _setup_env(tmp_path)
    try:
        send_email(
            conn,
            "furatixxx@gmail.com",
            "HealSync Test Thread",
            "Reply YES or NO.",
            category="medicine_reminder",
            idempotency_key="tw-test-1",
        )
        out = conn.execute("SELECT message_id, conversation_id FROM email_outbox WHERE idempotency_key='tw-test-1'").fetchone()
        assert out is not None

        # Unknown sender cannot verify or alter records
        unk = process_inbound_email(
            conn, None, "stranger@evil.example", f"Re: [{out['conversation_id']}]",
            "YES", message_id="<unk-1@test>", in_reply_to=out["message_id"], verification="unverified",
        )
        assert unk["status"] == "pending_review"
        row = conn.execute("SELECT verification FROM email_messages WHERE id=?", (unk["id"],)).fetchone()
        assert row["verification"] == "unverified"

        # Duplicate Message-ID is rejected idempotently
        dup = process_inbound_email(
            conn, None, "stranger@evil.example", f"Re: [{out['conversation_id']}]",
            "YES", message_id="<unk-1@test>", in_reply_to=out["message_id"], verification="unverified",
        )
        assert dup["skipped"] is True
        assert dup["reason"] == "duplicate_message_id"

        # Missing reference lands in unmatched queue
        unm = process_inbound_email(
            conn, None, "furatixxx@gmail.com", "Random unrelated email",
            "<script>alert(1)</script>Hello doctor", message_id="<unm-1@test>", verification="unverified",
        )
        assert unm["status"] == "unmatched"
        stored = conn.execute("SELECT body FROM email_messages WHERE id=?", (unm["id"],)).fetchone()
        assert "<script>" not in stored["body"]

        # Malicious executable attachment is flagged and never retained
        raw_bad = (
            b"From: furatixxx@gmail.com\r\n"
            b"To: mediconnect.system.agent@gmail.com\r\n"
            b"Subject: Test attach\r\n"
            b"Message-ID: <att-1@test>\r\n"
            b"MIME-Version: 1.0\r\n"
            b"Content-Type: multipart/mixed; boundary=\"B\"\r\n\r\n"
            b"--B\r\nContent-Type: text/plain\r\n\r\nHello\r\n"
            b"--B\r\nContent-Type: application/octet-stream\r\nContent-Disposition: attachment; filename=\"evil.exe\"\r\n\r\nMZ\x90\x00\r\n"
            b"--B--\r\n"
        )
        att_res = ingest_raw_email(conn, None, raw_bad)
        att_row = conn.execute("SELECT attachments, error FROM email_messages WHERE id=?", (att_res["id"],)).fetchone()
        assert "rejected" in att_row["attachments"]
        assert "unsafe_attachment" in att_row["error"]
    finally:
        conn.close()
