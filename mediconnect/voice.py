"""Sarvam AI multilingual voice escalation demo (with neural TTS fallback for real speech)."""

from __future__ import annotations

import asyncio
import base64
import json
import math
import os
import shutil
import sqlite3
import struct
import subprocess
import urllib.request
import wave
from pathlib import Path
from typing import Any

from .db import log_audit

SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"

VOICE_SCRIPTS = {
    "Hindi": (
        "नमस्ते {name}, मैं HealSync AI केयर असिस्टेंट बोल रहा हूँ। "
        "आपकी दवाई {medicine} की हाल की खुराक छूट गई है। "
        "कृपया अपनी दवाई समय पर लें, या यदि कोई परेशानी है तो अपने डॉक्टर से संपर्क करें।"
    ),
    "English": (
        "Hello {name}, this is the HealSync AI care assistant. "
        "We noticed missed doses for your prescribed medicine {medicine}. "
        "Please take your dose on schedule or reply if you are experiencing any side effects."
    ),
}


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

        voice = "hi-IN-SwaraNeural" if language.lower() == "hindi" else "en-IN-NeerjaNeural"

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

        lang = "hi" if language.lower() == "hindi" else "en"
        gTTS(text=script, lang=lang, tld="co.in").save(str(out_mp3))
        return out_mp3.is_file() and out_mp3.stat().st_size > 0
    except Exception:
        return False


def _mp3_to_wav(mp3_path: Path, wav_path: Path) -> bool:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False
    res = subprocess.run(
        [ffmpeg, "-y", "-i", str(mp3_path), "-ar", "16000", "-ac", "1", str(wav_path)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return res.returncode == 0 and wav_path.is_file() and wav_path.stat().st_size > 0


def run_sarvam_voice_demo(
    conn: sqlite3.Connection,
    patient_id: str,
    medicine: str,
    output_dir: str | Path = "voice_demos",
) -> dict[str, Any]:
    """Generate a multilingual voice escalation script and real spoken audio file."""
    patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
    name = patient["name"] if patient else patient_id
    language = (patient["language"] if patient else "English") or "English"
    template = VOICE_SCRIPTS.get(language, VOICE_SCRIPTS["English"])
    script = template.format(name=name, medicine=medicine)

    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    transcript_file = out_path / f"sarvam_call_{patient_id}.txt"
    transcript_file.write_text(
        f"Sarvam AI Voice Escalation Demo\n"
        f"Patient: {name} ({patient_id})\n"
        f"Language: {language}\n"
        f"Medicine: {medicine}\n"
        f"Script:\n{script}\n",
        encoding="utf-8",
    )

    wav_path = out_path / f"sarvam_call_{patient_id}.wav"
    mp3_path = out_path / f"sarvam_call_{patient_id}.mp3"
    audio_file = ""
    tts_status = ""

    api_key = os.environ.get("SARVAM_API_KEY", "").strip()
    if api_key:
        lang_code = "hi-IN" if language.lower() == "hindi" else "en-IN"
        payload = {
            "inputs": [script],
            "target_language_code": lang_code,
            "speaker": "meera",
            "model": "bulbul:v2",
        }
        req = urllib.request.Request(
            SARVAM_TTS_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "api-subscription-key": api_key,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            audios = data.get("audios") or []
            if audios:
                wav_path.write_bytes(base64.b64decode(audios[0]))
                audio_file = str(wav_path)
                tts_status = "generated_sarvam_wav"
        except Exception as exc:
            tts_status = f"sarvam_api_error: {exc}"

    if not audio_file:
        if _synthesize_edge_tts(script, language, mp3_path):
            if _mp3_to_wav(mp3_path, wav_path):
                mp3_path.unlink(missing_ok=True)
                audio_file = str(wav_path)
            else:
                audio_file = str(mp3_path)
            tts_status = "generated_neural_speech (edge-tts)"
        elif _synthesize_gtts(script, language, mp3_path):
            if _mp3_to_wav(mp3_path, wav_path):
                mp3_path.unlink(missing_ok=True)
                audio_file = str(wav_path)
            else:
                audio_file = str(mp3_path)
            tts_status = "generated_speech (gTTS)"
        else:
            _write_demo_wav(wav_path)
            audio_file = str(wav_path)
            tts_status = "offline_tone_fallback"

    log_audit(
        conn,
        "sarvam_voice_agent",
        "voice_demo_generated",
        patient_id,
        f"lang={language} status={tts_status}",
    )
    return {
        "patient_id": patient_id,
        "patient_name": name,
        "language": language,
        "medicine": medicine,
        "script": script,
        "transcript_file": str(transcript_file),
        "audio_file": audio_file,
        "tts_status": tts_status,
    }
