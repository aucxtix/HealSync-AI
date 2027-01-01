# HealSync AI — Two-Way Email & Cost-Efficient Voice Reminder Deployment Guide

## 1. Architecture Overview
- **Outbound SMTP (`mediconnect/notifications.py`):** Role-scoped sender mailboxes (`system`, `doctor`, `pharmacy`, `lab` relay) with persisted `Message-ID`, `In-Reply-To`, `References`, `conversation_id` (`HS-<hex32>`), idempotency keys, HTML/plain-text alternatives, and retry protection.
- **Inbound IMAP Receiver (`mediconnect/inbox.py`):** UID-based `BODY.PEEK[]` polling over TLS (`imap.gmail.com:993`), HTML sanitization, attachment magic-byte validation (`<= 2 MB`, metadata-only), spam/bounce filtering, sender verification, duplicate `Message-ID` protection, intent classification (`approval`, `decline`, `custom_preference`, `clinical_query`, `clarification_required`, `unrelated_message`), and safe `clinical_query` routing to the treating doctor.
- **Email-Based Voice Reminders (`mediconnect/voice_reminders.py` & `mediconnect/voice.py`):** Triggers personalized **Hindi / English / Gujarati** voice reminders via **Sarvam AI TTS (`bulbul:v2`)** strictly after **`2` consecutive `Not Taken` responses** (configurable via `VOICE_REMINDER_THRESHOLD`). Delivers email-compatible **MP3 audio attachments**, expiring opaque playback links (`/api/voice-reminders/audio/{token}`), and one-click **Taken / Not Taken / Need Help** buttons — without expensive automated telephone calls.
- **Cost Optimization:** SHA-256 content-hash cache (`audio_assets`), `TTS_MAX_RETRIES`, `tts_usage_log` tracking cache hits/failures/approx. Sarvam character counts, and local `edge-tts` / `gTTS` fallback when Sarvam is unavailable.

## 2. Environment Variables (`.env`)
Copy `.env.example` to `.env` (never commit `.env`):

| Variable | Purpose | Default / Example |
| :--- | :--- | :--- |
| `SMTP_HOST`, `SMTP_PORT` | Outbound Gmail SMTP | `smtp.gmail.com`, `587` |
| `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM` | System / Admin mailbox + 16-char Google App Password | `mediconnect.system.agent@gmail.com` |
| `DOCTOR_SMTP_USER`, `DOCTOR_SMTP_PASS` | Doctor mailbox | `mediconnect.doctor7@gmail.com` |
| `PHARMACY_SMTP_USER`, `PHARMACY_SMTP_PASS` | Pharmacy mailbox | `mediconnect.pharma07@gmail.com` |
| `IMAP_HOST`, `IMAP_PORT`, `IMAP_USER`, `IMAP_PASS` | Dedicated inbound mailbox polled by worker | `imap.gmail.com`, `993` |
| `IMAP_TRUSTED_AUTHSERV_ID` | Optional receiver `Authentication-Results` authserv-id for strict DMARC verification | *(empty locally)* |
| `EMAIL_REPLY_TO` | Mailbox where all replies land | Same as `IMAP_USER` / `SMTP_USER` |
| `SARVAM_API_KEY` | Sarvam AI TTS (`bulbul:v2`) API subscription key | *(required for live Sarvam TTS)* |
| `VOICE_REMINDER_THRESHOLD` | Consecutive `Not Taken` count before triggering voice email | `2` |
| `VOICE_LINK_TTL_HOURS` | Expiration for opaque audio playback & action-button links | `48` |
| `TTS_MAX_RETRIES` | Max Sarvam API retry attempts before fallback | `2` |
| `PUBLIC_API_BASE_URL` | Base HTTPS URL used inside email action/playback links | `http://127.0.0.1:8000` (dev) / `https://api.yourdomain.com` (prod) |

## 3. Gmail Setup Checklist
1. Enable **2-Step Verification** on each HealSync Google Account.
2. Generate a **16-character App Password** (`xxxx xxxx xxxx xxxx`) under Google Account → Security → App passwords.
3. Enable **IMAP** in Gmail Settings → Forwarding and POP/IMAP.
4. Keep **System**, **Doctor**, and **Pharmacy** credentials strictly in server `.env`.

## 4. Database Migrations
Tables are created automatically and idempotently on server startup (`init_platform_db` / `init_conversation_schema` / `init_voice_reminder_tables`):
- `email_conversations`, `email_messages`, `email_outbox` (with `html_body`, `conversation_id`, `idempotency_key`)
- `voice_reminder_events`, `audio_assets`, `tts_usage_log`

## 5. Running Locally & Production
- **API:** `uvicorn backend.app:app --host 127.0.0.1 --port 8000`
- **Background Worker (single instance):** `python3 -m backend.worker --interval 30 --enable-inbox --enable-heal`
- **Frontend:** `cd frontend && npm run build && npm run start -- -p 3000 -H 127.0.0.1`
- **Tests:** `python3 -m pytest tests/ -v`

## 6. Admin Review & Monitoring
Open `/admin` → **Inbox & Voice Monitor** to inspect:
- Received, unmatched, pending-review, processed, and failed inbound emails
- Full conversation thread viewer & resolution controls (`reviewed` / `dismissed` + audit note)
- Voice reminder events, cache hits, TTS failure counts, approx. Sarvam characters billed, and **Clean Expired Links**

## 7. Troubleshooting
- **SMTP drops connection (`Connection unexpectedly closed`):** Confirm the Gmail App Password has exactly **16 characters** (without spaces) and 2FA is enabled.
- **Inbound email stays `unverified`:** Expected unless `IMAP_TRUSTED_AUTHSERV_ID` matches your receiver's stripped `Authentication-Results` header with `dmarc=pass`; unverified messages are safely queued for Admin review and never mutate patient consent.
- **Audio link returns `410 Gone`:** Token expired after `VOICE_LINK_TTL_HOURS`; sign in to the Patient Portal or trigger a fresh reminder.
- **Audio uses `edge-tts` / `gTTS` instead of Sarvam:** Verify `SARVAM_API_KEY` is valid and check `tts_usage_log` error details in `/admin` → **Inbox & Voice Monitor**.
