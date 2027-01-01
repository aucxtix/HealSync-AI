"""Sarvam AI multilingual voice generator with Hindi/English/Gujarati, MP3 output, retries & SHA-256 caching."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import math
import os
import shutil
import sqlite3
import struct
import subprocess
import time
import urllib.request
import wave
from pathlib import Path
from typing import Any

from .db import log_audit

SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"

# Exact polite, doctor-record-grounded scripts (never fabricates dosage/timing/alternatives).
VOICE_SCRIPTS = {
    "Hindi": (
        "नमस्ते {name} जी, आपकी डॉक्टर द्वारा बताई गई {medicine} दवाई लेने का समय हो गया है। "
        "कृपया अपने निर्धारित शेड्यूल के अनुसार दवाई लें। "
        "अगर आपको कोई दिक्कत हो रही है या दवाई लेने में कोई समस्या है, "
        "तो HealSync AI के माध्यम से अपनी स्वास्थ्य टीम से संपर्क करें।"
    ),
    "English": (
        "Hello {name}, it is time to take your doctor-prescribed {medicine}. "
        "Please follow your prescribed schedule. "
        "If you are experiencing any discomfort or difficulty taking this medicine, "
        "please reach out to your care team through HealSync AI."
    ),
    "Gujarati": (
        "નમસ્તે {name} જી, તમારી ડોક્ટરે લખી આપેલી {medicine} દવા લેવાનો સમય થઈ ગયો છે. "
        "કૃપા કરીને તમારા નિર્ધારિત સમય મુજબ દવા લો. "
        "જો તમને કોઈ તકલીફ હોય અથવા દવા લેવામાં મુશ્કેલી પડે, "
        "તો HealSync AI દ્વારા તમારી આરોગ્ય ટીમનો સંપર્ક કરો."
    ),
}

LANG_CODES = {
    "hindi": "hi-IN",
    "english": "en-IN",
    "gujarati": "gu-IN",
}


def init_voice_tables(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS audio_assets (
            cache_key TEXT PRIMARY KEY,
            language TEXT NOT NULL,
            provider TEXT NOT NULL,
            script_text TEXT NOT NULL,
            file_path TEXT NOT NULL,
            mime_type TEXT NOT NULL DEFAULT 'audio/mpeg',
            size_bytes INTEGER NOT NULL DEFAULT 0,
            char_count INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            last_used_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS tts_usage_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id TEXT NOT NULL,
            medicine TEXT NOT NULL DEFAULT '',
            language TEXT NOT NULL,
            provider TEXT NOT NULL,
            char_count INTEGER NOT NULL DEFAULT 0,
            cache_hit INTEGER NOT NULL DEFAULT 0,
            attempt_number INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL,
            error_detail TEXT NOT NULL DEFAULT '',
            audio_file TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );

        CREATE INDEX IF NOT EXISTS idx_tts_usage_created ON tts_usage_log(created_at);
        """
    )
    conn.commit()


def _log_tts_usage(
    conn: sqlite3.Connection,
    patient_id: str,
    medicine: str,
    language: str,
    provider: str,
    char_count: int,
    cache_hit: bool,
    attempt_number: int,
    status: str,
    error_detail: str = "",
    audio_file: str = "",
) -> None:
    init_voice_tables(conn)
    conn.execute(
        """
        INSERT INTO tts_usage_log (
            patient_id, medicine, language, provider, char_count,
            cache_hit, attempt_number, status, error_detail, audio_file
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            patient_id,
            medicine,
            language,
            provider,
            char_count,
            1 if cache_hit else 0,
            attempt_number,
            status,
            error_detail[:500],
            audio_file,
        ),
    )


def _write_demo_wav(wav_path: Path, duration_sec: float = 1.5, sample_rate: int = 16000) -> None:
    """Last-resort offline tone fallback when no TTS engine is reachable."""
    total_frames = int(duration_sec * sample_rate)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(total_frames):
            t = i / sample_rate
            amp = int(6000 * math.sin(2 * math.pi * 523.25 * t) * min(1.0, (duration_sec - t) * 4))
            frames.extend(struct.pack("<h", amp))
        wf.writeframes(bytes(frames))


def _synthesize_edge_tts(script: str, language: str, out_mp3: Path) -> bool:
    try:
        import edge_tts

        lang = language.lower()
        if lang == "hindi":
            voice = "hi-IN-SwaraNeural"
        elif lang == "gujarati":
            voice = "gu-IN-DhwaniNeural"
        else:
            voice = "en-IN-NeerjaNeural"

        async def _save() -> None:
            communicate = edge_tts.Communicate(script, voice)
            await communicate.save(str(out_mp3))

        asyncio.run(_save())
        return out_mp3.is_file() and out_mp3.stat().st_size > 0
    except Exception:
        return False


def _synthesize_gtts(script: str, language: str, out_mp3: Path) -> bool:
    try:
        from gtts import gTTS

        lang_l = language.lower()
        lang = "hi" if lang_l == "hindi" else ("gu" if lang_l == "gujarati" else "en")
        gTTS(text=script, lang=lang, tld="co.in").save(str(out_mp3))
        return out_mp3.is_file() and out_mp3.stat().st_size > 0
    except Exception:
        return False


def _convert_audio(src: Path, dst: Path, args: list[str]) -> bool:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or not src.is_file():
        return False
    res = subprocess.run(
        [ffmpeg, "-y", "-i", str(src), *args, str(dst)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return res.returncode == 0 and dst.is_file() and dst.stat().st_size > 0


def build_voice_script(patient_name: str, medicine: str, language: str = "English") -> tuple[str, str]:
    """Build deterministic doctor-record-grounded reminder script (no invented dosage/timing)."""
    norm_lang = "Hindi" if language.lower() == "hindi" else ("Gujarati" if language.lower() == "gujarati" else "English")
    template = VOICE_SCRIPTS[norm_lang]
    return norm_lang, template.format(name=(patient_name or "Patient").strip(), medicine=medicine.strip())


def run_sarvam_voice_demo(
    conn: sqlite3.Connection,
    patient_id: str,
    medicine: str,
    output_dir: str | Path = "voice_demos",
    *,
    language_override: str = "",
    use_cache: bool = True,
    max_retries: int | None = None,
) -> dict[str, Any]:
    """Generate (or reuse cached) personalized multilingual voice reminder audio."""
    init_voice_tables(conn)
    patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
    name = patient["name"] if patient else patient_id
    raw_lang = language_override or (patient["language"] if patient else "English") or "English"
    language, script = build_voice_script(name, medicine, raw_lang)
    char_count = len(script)

    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    transcript_file = out_path / f"sarvam_call_{patient_id}.txt"
    transcript_file.write_text(
        f"Sarvam AI Email Voice Reminder\n"
        f"Patient: {name} ({patient_id})\n"
        f"Language: {language}\n"
        f"Medicine: {medicine}\n"
        f"Script:\n{script}\n",
        encoding="utf-8",
    )

    cache_key = hashlib.sha256(f"{language}|meera|bulbul:v2|{script}".encode("utf-8")).hexdigest()
    if use_cache:
        cached = conn.execute("SELECT * FROM audio_assets WHERE cache_key = ?", (cache_key,)).fetchone()
        if cached and Path(cached["file_path"]).is_file() and Path(cached["file_path"]).stat().st_size > 0:
            conn.execute("UPDATE audio_assets SET last_used_at = datetime('now') WHERE cache_key = ?", (cache_key,))
            _log_tts_usage(
                conn, patient_id, medicine, language, "cache_hit", char_count,
                cache_hit=True, attempt_number=1, status="ok", audio_file=cached["file_path"],
            )
            conn.commit()
            return {
                "patient_id": patient_id,
                "patient_name": name,
                "language": language,
                "medicine": medicine,
                "script": script,
                "transcript_file": str(transcript_file),
                "audio_file": cached["file_path"],
                "mime_type": cached["mime_type"],
                "tts_status": f"cache_hit ({cached['provider']})",
                "provider": cached["provider"],
                "cache_hit": True,
                "char_count": char_count,
            }

    mp3_path = out_path / f"voice_{cache_key[:16]}.mp3"
    wav_path = out_path / f"voice_{cache_key[:16]}.wav"
    # Keep legacy patient-named file updated for /api/voice/{patient_id}/audio backwards compatibility
    legacy_wav = out_path / f"sarvam_call_{patient_id}.wav"
    legacy_mp3 = out_path / f"sarvam_call_{patient_id}.mp3"

    audio_file = ""
    mime_type = "audio/mpeg"
    provider = ""
    tts_status = ""
    retries = max_retries if max_retries is not None else int(os.environ.get("TTS_MAX_RETRIES", "2"))
    retries = max(1, min(retries, 4))

    api_key = os.environ.get("SARVAM_API_KEY", "").strip()
    if api_key:
        lang_code = LANG_CODES.get(language.lower(), "en-IN")
        payload = {
            "inputs": [script],
            "target_language_code": lang_code,
            "speaker": "meera",
            "model": "bulbul:v2",
        }
        last_err = ""
        for attempt in range(1, retries + 1):
            try:
                req = urllib.request.Request(
                    SARVAM_TTS_URL,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json",
                        "api-subscription-key": api_key,
                    },
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=20) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                audios = data.get("audios") or []
                if not audios:
                    raise ValueError("Empty audio response from Sarvam API")
                wav_path.write_bytes(base64.b64decode(audios[0]))
                # Prefer email-compatible MP3 when ffmpeg is available
                if _convert_audio(wav_path, mp3_path, ["-codec:a", "libmp3lame", "-qscale:a", "4"]):
                    audio_file = str(mp3_path)
                    mime_type = "audio/mpeg"
                    shutil.copyfile(mp3_path, legacy_mp3)
                else:
                    audio_file = str(wav_path)
                    mime_type = "audio/wav"
                shutil.copyfile(wav_path, legacy_wav)
                provider = "sarvam_bulbul_v2"
                tts_status = "generated_sarvam_mp3" if mime_type == "audio/mpeg" else "generated_sarvam_wav"
                _log_tts_usage(
                    conn, patient_id, medicine, language, provider, char_count,
                    cache_hit=False, attempt_number=attempt, status="ok", audio_file=audio_file,
                )
                break
            except Exception as exc:
                last_err = str(exc)
                _log_tts_usage(
                    conn, patient_id, medicine, language, "sarvam_bulbul_v2", char_count,
                    cache_hit=False, attempt_number=attempt, status="failed", error_detail=last_err,
                )
                if attempt < retries:
                    time.sleep(0.6)
        if not audio_file:
            tts_status = f"sarvam_api_error: {last_err}"

    if not audio_file:
        if _synthesize_edge_tts(script, language, mp3_path):
            audio_file = str(mp3_path)
            mime_type = "audio/mpeg"
            shutil.copyfile(mp3_path, legacy_mp3)
            _convert_audio(mp3_path, legacy_wav, ["-ar", "16000", "-ac", "1"])
            provider = "edge_tts"
            tts_status = "generated_neural_speech (edge-tts)"
            _log_tts_usage(
                conn, patient_id, medicine, language, provider, char_count,
                cache_hit=False, attempt_number=1, status="ok", audio_file=audio_file,
            )
        elif _synthesize_gtts(script, language, mp3_path):
            audio_file = str(mp3_path)
            mime_type = "audio/mpeg"
            shutil.copyfile(mp3_path, legacy_mp3)
            _convert_audio(mp3_path, legacy_wav, ["-ar", "16000", "-ac", "1"])
            provider = "gtts"
            tts_status = "generated_speech (gTTS)"
            _log_tts_usage(
                conn, patient_id, medicine, language, provider, char_count,
                cache_hit=False, attempt_number=1, status="ok", audio_file=audio_file,
            )
        else:
            _write_demo_wav(wav_path)
            shutil.copyfile(wav_path, legacy_wav)
            audio_file = str(wav_path)
            mime_type = "audio/wav"
            provider = "offline_tone"
            tts_status = "offline_tone_fallback"
            _log_tts_usage(
                conn, patient_id, medicine, language, provider, char_count,
                cache_hit=False, attempt_number=1, status="fallback", audio_file=audio_file,
            )

    file_size = Path(audio_file).stat().st_size if Path(audio_file).is_file() else 0
    if provider != "offline_tone" and file_size > 0:
        conn.execute(
            """
            INSERT OR REPLACE INTO audio_assets (
                cache_key, language, provider, script_text, file_path, mime_type, size_bytes, char_count, last_used_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
            """,
            (cache_key, language, provider, script, audio_file, mime_type, file_size, char_count),
        )

    log_audit(
        conn,
        "sarvam_voice_agent",
        "voice_demo_generated",
        patient_id,
        f"lang={language} provider={provider} status={tts_status}",
    )
    conn.commit()
    return {
        "patient_id": patient_id,
        "patient_name": name,
        "language": language,
        "medicine": medicine,
        "script": script,
        "transcript_file": str(transcript_file),
        "audio_file": audio_file,
        "mime_type": mime_type,
        "tts_status": tts_status,
        "provider": provider,
        "cache_hit": False,
        "char_count": char_count,
    }
