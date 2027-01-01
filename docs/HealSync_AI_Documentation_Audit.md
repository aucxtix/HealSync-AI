# HealSync AI — Documentation Inspection & Code Truth Audit

**Audit Date:** 2027-01-01  
**Source of Truth:** Direct static inspection of `/home/furatixx/Desktop/HealthCare` (`mediconnect/`, `backend/`, `frontend/`, `tests/`, `healsync.db`, `docker-compose.yml`, `.env.example`), plus live server verification (`http://127.0.0.1:8000/openapi.json` and `http://127.0.0.1:3000`) and live automated test execution (`python3 -m pytest tests/ -v`).

---

## 1. Repository Artifacts Inspected

- **Core Multi-Agent Engine (`mediconnect/`):** `db.py`, `rules.py`, `llm.py`, `agents.py`, `notifications.py`, `inbox.py`, `adherence.py`, `voice.py`, `healing.py`, `email_policy.py`, `email_router.py`, `email_templates.py` (~3,167 lines of Python).
- **FastAPI Backend (`backend/`):** `app.py`, `auth.py`, `config.py`, `schema.py`, `worker.py`, plus 10 routers (`admin.py`, `ai_ops.py`, `auth.py`, `continuity.py`, `doctors.py`, `email_governance.py`, `labs.py`, `patients.py`, `pharmacy.py`, `pulse.py` — ~3,713 lines of Python).
- **Next.js Frontend (`frontend/src/`):** App Router pages (`/`, `/login`, `/register`, `/patient`, `/doctor`, `/pharmacy`, `/lab`, `/admin`), `lib/api.ts`, `globals.css`, `layout.tsx`, and custom React Bits / editorial components (`PortalShell.tsx`, `PulsePanel.tsx`, `ContinuityWidgets.tsx`, `ThemeProvider.tsx`, `WorkflowShowcase.tsx`, `HealSyncWorkflowRelay.tsx`, `AgentRelay.jsx`, `FlipCard.jsx`, `GlideSelect.jsx`, `BellToggle.jsx`, `TextLoop.jsx`, `DepthText.jsx`, `StaggeredMenu.jsx`, `ReflectiveCard.jsx`, `Antigravity.tsx`, `HealSyncLogo.tsx`, `UiverseElements.tsx`, `ActionButton.tsx`).
- **Live SQLite Database (`healsync.db`):** Inspected `sqlite_master` + `PRAGMA table_info` + `PRAGMA index_list` across all **32** tables.
- **Automated Test Suite (`tests/`):** Executed all 5 test modules (`test_api.py`, `test_continuity_master.py`, `test_email_policy.py`, `test_mediconnect.py`, `test_pulse_v2.py`) — **20/20 tests passing** in 34.69s (with `python3 -m pytest tests/ -v`).

---

## 2. Feature Implementation Classification

| Area / Feature | Classification | Evidence & Technical Notes |
| :--- | :--- | :--- |
| Five-Role Auth & Server-Side RBAC | **Fully Implemented** | `backend/auth.py` (bcrypt, HS256 JWT, `revoked_tokens`, `require_roles()`, `ensure_patient_access()`, 30 req/60s rate limit). |
| Global Double-Submit Guard | **Fully Implemented** | `backend/app.py` (`global_double_submit_guard` SHA-256 lock returning `HTTP 409` on concurrent/3.5s repeat mutations). |
| Master Agent + 6 Sub-Agents (`tool_calls`) | **Fully Implemented** | `mediconnect/agents.py` + `mediconnect/llm.py` OpenAI-compatible tool loop with retry logic; Admin can switch Online (Gemini API key) vs Local (Ollama). |
| Deterministic Rules & Proposal Validation | **Fully Implemented** | `mediconnect/rules.py` (`validate_proposals`, `approve_task`, `submit_doctor_order`, `update_delivery_status`). |
| Admin Physical Verification Onboarding | **Fully Implemented** | `backend/routers/continuity.py` (`/api/continuity/verifications/*` + `onboarding_verifications` table requiring `credentials_ref` + `interview_notes`). |
| Doctor Prescriptions (Versioned) & Amendments | **Fully Implemented** | `backend/routers/doctors.py` (`tasks` + `prescription_versions` table). |
| Patient Pharmacy Consent (`APPROVE` / `DENY`) | **Fully Implemented** | `backend/routers/continuity.py` (`prescription_consents` table, expiring URL-safe token, filters out unapproved Rx for pharmacists). |
| Smart 4-Option Medication Reminders + Legacy Adherence | **Fully Implemented** | `continuity.py` (`Taken`/`Not Taken`/`Remind Me Later`/`Need Help` in `reminder_responses`) and `adherence.py` (`YES`/`NO`/`IGNORE` with escalation). |
| Role-Based Email Governance & Smart Routing | **Fully Implemented** | `email_policy.py` (6 mailboxes, 36-pair matrix, `authorize_email_send()`), `email_router.py`, `email_templates.py`, `notifications.py` (non-threading `[HS-XXXXX]` vs `In-Reply-To`). |
| IMAP Inbox Auto-Reply Polling | **Fully Implemented** | `mediconnect/inbox.py` (SSL 30s timeout with retry, deduplication in `email_inbound_log`, template acknowledgement + routed agent reply). |
| Multilingual Voice Reminders (Sarvam / Neural TTS) | **Partially Implemented** | Real spoken `.wav`/`.mp3` generation works via `edge-tts`/`gTTS` fallback (`mediconnect/voice.py`); live Sarvam `bulbul:v2` API authenticated (`HTTP 402` quota exhausted in current key); telephony calls are file previews, not PSTN calls. |
| Lab Collection & Private Report Uploads | **Fully Implemented** | `labs.py` & `patients.py` (`private_uploads/`, PDF/JPG/PNG <= 10 MB, `collection_assignments`, `lab_verified` gate, `reviewed_by_doctor`). |
| HealSync Pulse, Care Gaps & Continuity Passport | **Fully Implemented** | `backend/routers/pulse.py` (`/alerts`, `/acknowledge`, `/care-gaps`, `/passport/{patient_id}`). |
| Self-Healing Engine & Background Worker | **Fully Implemented** | `mediconnect/healing.py` (`guard_decision` + retries) + `backend/worker.py`. |
| Light / Dark / System Theme + Zero FOUC + React Bits | **Fully Implemented** | `ThemeProvider.tsx`, `layout.tsx` (`FOUC_SCRIPT`), `globals.css`, gliding sidebar (`PortalShell.tsx`), `AgentRelay`, `FlipCard`, `GlideSelect`, `BellToggle`, `TextLoop`, `DepthText`, `StaggeredMenu`, `ReflectiveCard`, `Antigravity`. |
| Admin Role `Run Agent` & Account `Run Demo` | **Fully Implemented** | `/api/admin/run-agent` and `/api/demo/scenarios`, `/api/demo/run`. |
| Local Ollama Execution | **Partially Implemented** | Admin API toggle and UI (`AdminLLMModeCard`) work cleanly; `ollama` binary/daemon itself is not installed on this workstation yet. |
| PostgreSQL Production Runtime & Migrations | **Partially Implemented** | `docker-compose.yml` defines `postgres:16-alpine` and `backend/config.py` inspects `DATABASE_URL`; however `backend/auth.py` and `mediconnect/db.py` directly open `sqlite3` (`healsync.db`), so a PostgreSQL driver/adapter is still needed before Postgres cutover. |
| Google Meet, SMS/WhatsApp & Real Payments | **Planned / Sandbox** | Meet links are deterministic demo URLs (`meet.google.com/heal-<slot>`); sponsorship contributions run in simulated sandbox mode; SMS/WhatsApp shows `not_configured`. |
| Patient Feedback & Moderation Workflow | **Not Implemented** | No `feedback` table, router, or moderation UI exists in the current repository. Documented honestly as Planned / Future Scope. |
| Emergency Support & Ambulance UI Workflow | **Removed / Deprecated** | Emergency UI buttons, forms, alerts, and landing showcase mentions were removed per product scope update. Legacy backend routes (`/api/emergency/*`), `ambulance_requests` table, and `check_emergency()` regex gate remain in code solely for safety regression compatibility (`test_mediconnect.py`). |

---

## 3. Documentation vs. Code Discrepancies Identified

1. **Outdated Palette in Earlier Docs (`PROJECT_ARCHITECTURE.md`, `V2_AUDIT_REPORT.md`, `IMPLEMENTATION_STATUS.md`):** Prior markdown files list Clinical Evergreen (`#123B35` / `#F7F6F0`) as the live web UI palette. Inspection of `frontend/src/app/globals.css` proves the live web platform evolved to an editorial **Warm Ivory (`#FAF8F5`) / Deep Navy (`#0F172A`, `#1B3B6F`) / Terracotta Coral (`#E05A47`) / Sage Green (`#2E8B67`) / Warm Gold (`#E6B43C`)** light theme paired with a Midnight Navy (`#0F141E` / `#171E2C`) dark theme. *(Per handbook styling instructions, the PDF documents themselves are styled in Clinical Evergreen while Part 11 accurately documents the live app tokens.)*
2. **Sub-Agent Count Docstring (`mediconnect/agents.py`):** Module docstring states *"5 specialized sub-agents"*, while `master_tools` in code actually registers **6** sub-agents (`doctor_agent`, `pharmacy_agent`, `diagnostic_agent`, `report_agent`, `followup_agent`, `adherence_agent`).
3. **Database Table Count:** Earlier project specs referenced 12 or 22 tables; live `sqlite_master` inspection of `healsync.db` confirms **32 tables**.
4. **`pytest` Invocation Path:** Running bare `pytest tests/ -v` fails collection (`ModuleNotFoundError: No module named 'backend'`); running `python3 -m pytest tests/ -v` from repo root passes **20/20**.
5. **Doctor Prescriptions vs. Separate Consent Creation:** `POST /api/doctor/prescriptions` stores active versioned prescriptions in `tasks` + `prescription_versions`, whereas `POST /api/continuity/consent/request` manages `prescription_consents` with token expiry. Both coexist cleanly; wiring automatic consent creation inside `POST /api/doctor/prescriptions` is a short-term improvement in the roadmap.
6. **Lab Outbound SMTP Relay:** `.env.example` lists `LAB_SMTP_USER`, while `mediconnect/notifications.py` routes `lab` role outbound mail through `mediconnect.system.agent@gmail.com` unless `LAB_USE_DIRECT_SMTP=true` is explicitly enabled.

---

## 4. Sensitive Data & Privacy Hygiene

No `.env` secrets, JWT signing keys, SMTP app passwords, Gemini/Sarvam API keys, or private files from `private_uploads/` were included in any Markdown, diagram, screenshot, or PDF deliverable. Demo account references use non-sensitive placeholders or pre-seeded synthetic fixture records (`priya@healsync.demo`, `rohan@healsync.demo`).
