"""Server configuration and truthful external integration status."""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent


def load_dotenv(env_path: Path | None = None) -> None:
    target = env_path or (ROOT_DIR / ".env")
    if not target.is_file():
        return
    for raw_line in target.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


load_dotenv()

IS_VERCEL = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))
_DEFAULT_DATA_ROOT = Path("/tmp/healsync") if IS_VERCEL else ROOT_DIR

DB_PATH = Path(os.environ.get("HEALSYNC_DB_PATH", str(_DEFAULT_DATA_ROOT / "healsync.db")))
UPLOAD_DIR = Path(os.environ.get("HEALSYNC_UPLOAD_DIR", str(_DEFAULT_DATA_ROOT / "private_uploads")))
VOICE_DIR = Path(os.environ.get("HEALSYNC_VOICE_DIR", str(_DEFAULT_DATA_ROOT / "voice_demos")))

for _dir in (DB_PATH.parent, UPLOAD_DIR, VOICE_DIR):
    try:
        _dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass

JWT_SECRET = os.environ.get("JWT_SECRET", "").strip() or secrets.token_urlsafe(32)
JWT_EXPIRE_HOURS = int(os.environ.get("JWT_EXPIRE_HOURS", "24"))
BOT_API_KEY = os.environ.get("BOT_API_KEY", "").strip() or "healsync-internal-bot-dev-key"

_cors_set = {
    o.strip()
    for o in os.environ.get(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    if o.strip()
}
for _host_var in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL", "VERCEL_BRANCH_URL"):
    _host = os.environ.get(_host_var, "").strip()
    if _host:
        _cors_set.add(_host if _host.startswith("http") else f"https://{_host}")
CORS_ORIGINS = sorted(_cors_set)


def get_integration_status() -> dict[str, dict[str, Any]]:
    """Report truthful configured vs demo/sandbox state for every external integration."""
    llm_key = os.environ.get("LOCAL_LLM_API_KEY", "").strip()
    llm_url = os.environ.get("LOCAL_LLM_BASE_URL", "http://localhost:11434/v1").strip()
    smtp_host = os.environ.get("SMTP_HOST", "").strip()
    smtp_pass = os.environ.get("SMTP_PASS", "").strip()
    pharm_pass = os.environ.get("PHARMACY_SMTP_PASS", "").replace(" ", "").strip()
    doc_pass = os.environ.get("DOCTOR_SMTP_PASS", "").replace(" ", "").strip()
    lab_pass = os.environ.get("LAB_SMTP_PASS", "").replace(" ", "").strip()
    pat_pass = os.environ.get("PATIENT_SMTP_PASS", "").replace(" ", "").strip()
    sarvam_key = os.environ.get("SARVAM_API_KEY", "").strip()
    database_url = os.environ.get("DATABASE_URL", "").strip()

    return {
        "database": {
            "mode": "postgresql" if database_url.startswith("postgres") else "sqlite",
            "status": "configured",
            "detail": "PostgreSQL URL set" if database_url.startswith("postgres") else "Local SQLite (healsync.db)",
        },
        "llm": {
            "mode": "live" if (llm_key or "localhost" in llm_url) else "demo",
            "status": "configured" if llm_key else "local_default",
            "detail": os.environ.get("LOCAL_LLM_MODEL", "llama3.2"),
        },
        "email_system": {
            "mode": "live" if (smtp_host and smtp_pass) else "sandbox",
            "status": "configured" if (smtp_host and smtp_pass) else "local_outbox",
            "detail": os.environ.get("SMTP_USER", "") or "Logged to email_outbox",
        },
        "email_inbound": {
            "mode": "imap" if (os.environ.get("IMAP_PASS") or smtp_pass) else "disabled",
            "status": "configured_not_verified" if (os.environ.get("IMAP_PASS") or smtp_pass) else "not_configured",
            "detail": "Requires inbox worker; automatic consent also requires trusted receiver authentication results. Configuration is not a live reception check.",
        },
        "email_doctor": {
            "mode": "live" if (doc_pass and len(doc_pass) == 16) else "fallback",
            "status": "configured" if (doc_pass and len(doc_pass) == 16) else "system_relay_fallback",
            "detail": os.environ.get("DOCTOR_SMTP_USER", "mediconnect.doctor7@gmail.com"),
        },
        "email_pharmacy": {
            "mode": "live" if (pharm_pass and len(pharm_pass) == 16) else "fallback",
            "status": "configured" if (pharm_pass and len(pharm_pass) == 16) else "system_relay_fallback",
            "detail": os.environ.get("PHARMACY_SMTP_USER", "mediconnect.pharma07@gmail.com"),
        },
        "email_lab": {
            "mode": "live" if (lab_pass and len(lab_pass) == 16) else "fallback",
            "status": "configured" if (lab_pass and len(lab_pass) == 16) else "system_relay_fallback",
            "detail": os.environ.get("LAB_SMTP_USER", "mediconnect.lab@gmail.com"),
        },
        "email_patient": {
            "mode": "live" if (pat_pass and len(pat_pass) == 16) else "fallback",
            "status": "configured" if (pat_pass and len(pat_pass) == 16) else "system_relay_fallback",
            "detail": os.environ.get("PATIENT_SMTP_USER", "furatixxx@gmail.com"),
        },
        "sarvam_voice": {
            "mode": "live" if sarvam_key else "neural_fallback",
            "status": "configured" if sarvam_key else "demo_edge_tts",
            "detail": "Sarvam bulbul:v2 API" if sarvam_key else "Local edge-tts / gTTS neural speech preview (no telephony)",
        },
        "google_meet": {
            "mode": "live" if os.environ.get("GOOGLE_MEET_CREDENTIALS") else "demo",
            "status": "configured" if os.environ.get("GOOGLE_MEET_CREDENTIALS") else "demo_link_generator",
            "detail": "Demo consultation URLs generated locally",
        },
        "sms_whatsapp": {
            "mode": "live" if os.environ.get("SMS_PROVIDER_KEY") else "demo",
            "status": "configured" if os.environ.get("SMS_PROVIDER_KEY") else "not_configured",
            "detail": "Requires SMS/WhatsApp provider credentials",
        },
        "payments": {
            "mode": "live" if os.environ.get("PAYMENT_PROVIDER_KEY") else "sandbox",
            "status": "configured" if os.environ.get("PAYMENT_PROVIDER_KEY") else "simulated",
            "detail": "Sponsorship contributions are simulated in sandbox mode",
        },
        "ambulance_dispatch": {
            "mode": "live" if os.environ.get("AMBULANCE_API_KEY") else "manual",
            "status": "configured" if os.environ.get("AMBULANCE_API_KEY") else "manual_workflow",
            "detail": "Call 112 + authorized manual dispatch tracking",
        },
    }
