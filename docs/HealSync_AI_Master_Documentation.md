# HEALSYNC AI
## Complete Project Blueprint & Technical Documentation
**Tagline:** *From Concept to Complete Healthcare Coordination Ecosystem*  
**Document Version:** 1.0 • **Documentation Date:** 2027-01-01 • **Repository Baseline:** Commit `db35715` (`main`)

---

## Table of Contents

1. [Project Foundation & Code Audit Summary](#part-1)
2. [Executive Project Overview (Beginner to Presentation Ready)](#part-2)
3. [Complete System Ecosystem & Role Matrix](#part-3)
4. [Complete End-to-End Workflows (A–J)](#part-4)
5. [Complete Technology Stack & Trade-Off Analysis](#part-5)
6. [System Architecture & Diagram Blueprint](#part-6)
7. [AI Agent Architecture: Deep Technical Breakdown](#part-7)
8. [Complete Database Documentation (32 Tables)](#part-8)
9. [API & Codebase Developer Reference](#part-9)
10. [Email Governance, Notifications & Voice Engine](#part-10)
11. [UI/UX, Theme Architecture & React Bits Showcase](#part-11)
12. [Security, Privacy & Responsible Healthcare Technology](#part-12)
13. [Zero-to-Running Local Development Guide](#part-13)
14. [Testing, Debugging & Troubleshooting Manual](#part-14)
15. [Deployment & Production Architecture](#part-15)
16. [Future Roadmap & Improvements](#part-16)
17. [Team Onboarding, Contribution Guide & Demo Scripts](#part-17)
18. [Glossary: Zero-to-Hero Technical Dictionary](#part-18)
19. [Visual Diagram Index & Live Screenshots](#part-19)
20. [Summary & Validation Record](#part-20)

---

<a id="part-1"></a>
## Part 1 — Repository Audit & Ground-Truth Classification

Before writing documentation, every module across `mediconnect/`, `backend/`, `frontend/src/`, `tests/`, `healsync.db`, `docker-compose.yml`, and `.env.example` was inspected directly against runtime behavior (`http://127.0.0.1:8000/openapi.json` and `http://127.0.0.1:3000`). Wherever earlier markdown summaries diverged from the current codebase, **live source code was treated as the single source of truth**.

### Codebase Scale & Verified Totals
- **Core Python Engine (`mediconnect/`):** 12 runtime modules (~3,167 lines) implementing database persistence, deterministic validation rules, OpenAI-compatible LLM tool execution, Master Agent + 6 sub-agents, policy-gated SMTP/IMAP notifications, voice generation, adherence escalation, and self-healing.
- **FastAPI Backend (`backend/`):** Entrypoint `app.py`, JWT/RBAC `auth.py`, config & integration status `config.py`, additive migrations `schema.py`, background daemon `worker.py`, and **10 API routers** exposing **84 unique paths / 92 HTTP operations**.
- **Next.js Frontend (`frontend/src/`):** App Router UI with **11 static/prerendered routes** (`/`, `/login`, `/register`, `/patient`, `/doctor`, `/pharmacy`, `/lab`, `/admin`, `/_not-found` + Next internals), 3-mode Light/Dark/System theme engine, and custom interactive components.
- **SQLite Database (`healsync.db`):** **32 relational tables** (12 original `mediconnect/db.py` tables + 20 additive platform, governance, Pulse, and continuity tables).
- **Automated Tests (`tests/`):** **20/20 passing** across 5 pytest modules (`34.69s`) via `python3 -m pytest tests/ -v`.

### Feature Implementation Status Classification

| Feature / Subsystem | Status | Ground-Truth Source & Notes |
| :--- | :--- | :--- |
| Five-Role Auth, bcrypt & HS256 JWT + JTI Revocation | **Fully Implemented** | `backend/auth.py`, `backend/routers/auth.py`, `users`, `revoked_tokens`. |
| Server-Side RBAC & Object Ownership Isolation | **Fully Implemented** | `require_roles()`, `ensure_patient_access()` in `backend/auth.py`. |
| Global Double-Submit Mutation Lock (`HTTP 409`) | **Fully Implemented** | `global_double_submit_guard` middleware in `backend/app.py` (3.5s cooldown). |
| Hierarchical Master Agent + 6 Proposal Sub-Agents | **Fully Implemented** | `mediconnect/agents.py` + `mediconnect/llm.py`. |
| Deterministic Rules Engine & Approval Flow | **Fully Implemented** | `mediconnect/rules.py` (`validate_proposals`, `approve_task`, `submit_doctor_order`). |
| Admin Physical Verification & Interview Onboarding | **Fully Implemented** | `backend/routers/continuity.py` + `onboarding_verifications`. |
| Versioned Digital Prescriptions & Amendments | **Fully Implemented** | `backend/routers/doctors.py` + `prescription_versions`. |
| Patient Pharmacy Consent (`APPROVE` / `DENY`) | **Fully Implemented** | `backend/routers/continuity.py` + `prescription_consents`. |
| Smart 4-Option Reminders + Legacy YES/NO/IGNORE | **Fully Implemented** | `continuity.py` (`reminder_responses`) + `adherence.py` (`adherence_logs`). |
| Centralized Email Governance & Smart Routing | **Fully Implemented** | `email_policy.py` (6 mailboxes, 36 matrix rules), `email_router.py`, `email_templates.py`, `notifications.py`. |
| IMAP Inbox Auto-Reply & Deduplication | **Fully Implemented** | `mediconnect/inbox.py` + `email_inbound_log` + `backend/worker.py`. |
| Home Diagnostics, Uploads & Lab Verification | **Fully Implemented** | `labs.py`, `patients.py`, `private_uploads/` (<=10 MB PDF/JPG/PNG). |
| HealSync Pulse, Care Gaps & Continuity Passport | **Fully Implemented** | `backend/routers/pulse.py` + `PulsePanel.tsx`. |
| Self-Healing Loop & Overdue Escalation | **Fully Implemented** | `mediconnect/healing.py` (`guard_decision` + retries). |
| Light/Dark/System Theme & React Bits UI | **Fully Implemented** | `ThemeProvider.tsx`, `PortalShell.tsx`, `AgentRelay`, `FlipCard`, `GlideSelect`, `BellToggle`, `TextLoop`, `DepthText`, `StaggeredMenu`, `ReflectiveCard`, `Antigravity`. |
| Multilingual Voice Reminders (Sarvam + Neural TTS) | **Partially Implemented** | Real spoken `.wav`/`.mp3` generation works via `edge-tts`/`gTTS`; Sarvam `bulbul:v2` API authenticates (`HTTP 402` credits depleted in dev key). Telephony PSTN dialing is not integrated. |
| Admin Online (Gemini) / Local (Ollama) LLM Toggle | **Partially Implemented** | Live API + UI switch (`GET/POST /api/admin/llm-mode`) implemented; `ollama` binary/daemon not installed on current host. |
| PostgreSQL Production Runtime | **Partially Implemented** | `docker-compose.yml` configures `postgres:16-alpine` and `DATABASE_URL`; runtime DB layer (`sqlite3`) still requires a Postgres adapter before cutover. |
| Google Meet / Payments / SMS & WhatsApp | **Planned / Sandbox** | Deterministic demo URLs, simulated `sponsorship_pool`, and unconfigured SMS key reported honestly by `/api/health`. |
| Patient Feedback Submission & Moderation | **Not Implemented** | No feedback tables, routes, or UI components exist yet (planned in Part 16). |
| Emergency & Ambulance Support UI | **Removed / Deprecated** | Emergency buttons, forms, and workflow stage removed per product scope update; legacy `/api/emergency/*` routes & `check_emergency()` regex remain only for backend safety test compatibility. |

---

<a id="part-2"></a>
## Part 2 — Executive Project Overview

### Identity & Positioning
- **Project Title:** **HealSync AI** (built atop the `mediconnect/` engine)
- **Category:** Digital HealthTech • Multi-Agent Healthcare Continuity Platform
- **Vision:** Ensure no patient is lost between a medical consultation, pharmacy fulfilment, diagnostic testing, and daily recovery.
- **Mission:** Connect patients, Admin-verified doctors, verified pharmacies, lab technicians, and administrators inside one audited workspace governed by deterministic safety rules, consent-first data sharing, and human-in-the-loop clinical control.

### Problem Statement & Why It Matters
Most clinics and telehealth tools stop functioning the moment a call ends:

- Prescriptions are misplaced or forwarded without explicit patient permission.
- Patients have no assurance that online pharmacies or doctors underwent real credential checks.
- Patients forget medicine schedules, skip doses due to side effects, or silently worsen between follow-ups.
- Doctors lack a unified timeline showing prescriptions, verified lab PDFs, pharmacy delivery progress, and recovery updates.
- Automated bots in healthcare risk hallucinating diagnoses or sending clinical data to wrong email addresses.

### Solution & Unique Selling Proposition (USP)
HealSync AI solves post-visit fragmentation with four architectural guarantees:

1. **Proposal-Only Multi-Agent AI:** Six specialized AI agents handle coordination logistics (`doctor_agent`, `pharmacy_agent`, `diagnostic_agent`, `report_agent`, `followup_agent`, `adherence_agent`), but deterministic rules validate every task and humans confirm clinical choices.
2. **Mandatory Physical Verification Onboarding:** Doctors and pharmacies require physical license/credential verification and documented in-person interview notes by an Admin before account activation.
3. **Consent-First Pharmacy Network:** Digital prescriptions stay strictly private to the patient until the patient explicitly clicks **APPROVE** on their secure consent prompt (`APPROVE` vs `DENY`).
4. **Policy-Enforced Role Communications & Audio Escalation:** Centralized `authorize_email_send()` governs every outgoing message, prevents accidental external leaks, delivers multilingual voice `.wav` dose reminders **only to the patient**, and alerts doctors with text-only notices on repeated misses.

### Problem vs. Solution Comparison

| Dimension | Traditional / Fragmented Care | HealSync AI Solution |
| :--- | :--- | :--- |
| Provider Trust | Self-declared profiles | Admin physical credential check + interview notes required |
| Prescription Privacy | Shared broadly or lost on paper | Patient chooses **APPROVE** or **DENY** before any pharmacy sees the Rx |
| AI Safety | Unbounded chatbot advice | Proposal-only agents; cannot diagnose, prescribe, or amend Rx |
| Dose Adherence | Patient relies on memory | Smart 4-option reminders + spoken `.wav` nudges on repeated misses |
| Lab Reports | Unverified attachments over chat | Private encrypted-disk storage, `lab_verified` gate, treating-doctor review |
| Email Hygiene | Arbitrary recipients & chaotic threads | 36-rule Sender→Recipient Matrix + `[HS-XXXXX]` anti-threading tags |

### Audience Explanations
- **Elevator Pitch (20 seconds):** *HealSync AI is a consent-first continuity-of-care platform that keeps patients, verified doctors, pharmacies, and diagnostic labs connected after every consultation—using proposal-only AI agents, smart medication reminders, and strict clinical guardrails.*
- **One-Minute Overview:** *Healthcare today breaks down after the prescription is written. HealSync AI bridges that gap with five role-isolated workspaces backed by FastAPI and Next.js. Admins physically interview and verify every doctor and pharmacy before activation. Doctors match with patients, conduct teleconsults or OPD visits, and issue versioned digital prescriptions. The patient decides via email or portal whether to APPROVE HealSync's verified pharmacy network or DENY and buy independently. Lab technicians manage home sample collections and verified report uploads, while smart reminders and voice nudges track adherence and feed a unified Continuity Passport.*
- **Five-Minute Technical Walkthrough:** Combines the architecture in Part 6 (layered separation: Next.js UI → FastAPI RBAC/Middleware → `mediconnect/` multi-agent engine → SQLite/SMTP/Voice), highlighting `validate_proposals()`, `authorize_email_send()`, `ensure_patient_access()`, and live worker self-healing.

![Figure 01 — Project Overview & Continuity Loop](HealSync_AI_Architecture_Diagrams/01_project_overview_diagram.svg)

---

<a id="part-3"></a>
## Part 3 — Complete System Ecosystem & Role Matrix

HealSync AI enforces strict separation across **5 human user roles** plus **1 restricted internal service bot role**.

![Figure 02 — Five-Role Ecosystem & Access Boundaries](HealSync_AI_Architecture_Diagrams/02_healthcare_ecosystem_diagram.svg)

### 1. Patient (`patient`)
- **Onboarding:** Self-registration via `/register` (`POST /api/auth/register`) or demo login. Receives a non-threaded welcome email.
- **Dashboard Capabilities (`/patient`):**
  - **Overview & Continuity Passport:** Assigned doctor card, adherence %, active prescriptions, pending approvals, upcoming reminders, and **Pharmacy Fulfilment Consent** (`APPROVE` / `DENY`) + **Smart Medication Reminder** (`Taken` / `Not Taken` / `Remind Me Later` / `Need Help`).
  - **AI Care Assistant:** Conversational coordinator (`POST /api/ai/chat`) backed by `master_agent`.
  - **Doctors & Booking:** Filter verified doctors by specialty, city, and language (`GET /api/doctors/match`) and book free slots (`POST /api/appointments/book`).
  - **Adherence & Voice:** Legacy `YES` / `NO` / `IGNORE` logging + Sarvam/neural voice `.wav` generator & player (`POST /api/voice/generate`).
  - **Recovery Check-ins, Medical Reports, Sponsorship & History:** Upload PDF/JPG/PNG reports (`<= 10 MB`), submit recovery updates, contribute sandbox sponsorship amounts, update medical history/allergies, and manage browser alert preferences (`<BellToggle />`).
- **Restricted From:** Issuing/amending prescriptions, editing another patient's record, accessing unrelated doctor/pharmacy internal queues, modifying email governance policies.

### 2. Doctor (`doctor`)
- **Onboarding:** Created/activated only after Admin physical credential check (`credentials_ref`) and in-person `interview_notes` in `onboarding_verifications`.
- **Dashboard Capabilities (`/doctor`):**
  - View **assigned patients only** (`treating_doctor_id == linked_entity_id`), full patient clinical chart, recovery check-ins, adherence alerts, and uploaded lab reports.
  - Manage teleconsultation and OPD availability slots (`POST/DELETE /api/doctor/slots`).
  - Record clinical notes (`POST /api/doctor/notes`), issue digital prescriptions (`POST /api/doctor/prescriptions`), and **amend existing prescriptions** with version tracking (`prescription_versions`).
  - Order diagnostic lab tests with automatic area-matched technician assignment (`POST /api/doctor/test-orders`) and mark verified reports as reviewed (`POST /api/doctor/reports/{lab_id}/review`).
- **Restricted From:** Accessing unassigned patients or amending prescriptions authored by another doctor.

### 3. Pharmacist (`pharmacist`)
- **Onboarding:** Mandatory physical pharmacy license check and Admin interview approval (`onboarding_verifications`).
- **Dashboard Capabilities (`/pharmacy`):**
  - Full inventory CRUD (`GET/POST/PATCH/DELETE /api/pharmacy/stock`) with automatic low-stock threshold alerts (`quantity <= 5`).
  - View **only patient-approved** prescription fulfilment requests (`WHERE decision = 'approved'` in `/api/continuity/consent`) and confirmed orders (`GET /api/pharmacy/orders`).
  - Advance delivery lifecycle via `<GlideSelect />`: `Pharmacy Notified` → `Order Confirmed` → `Processing` → `Out for Delivery` → `Delivered` (triggering automated patient email + initial medicine reminder upon delivery).
- **Restricted From:** Creating, editing, or modifying doctor prescriptions; seeing declined or pending-consent prescriptions.

### 4. Lab Technician (`lab_tech`)
- **Dashboard Capabilities (`/lab`):**
  - Update service city (`area`) and availability toggle (`PATCH /api/lab/availability`).
  - View and update **assigned** home sample collections (`assigned` → `accepted` → `sample_collected` → `processing` → `completed` → `cancelled`) via `<GlideSelect />`.
  - Verify uploaded diagnostic reports (`POST /api/lab/reports/{lab_id}/verify`, setting `lab_verified = 1`).
- **Restricted From:** Viewing unassigned patients, editing prescriptions, or downloading reports of unassigned patients.

### 5. Admin (`admin`) & Service Bot (`bot`)
- **Admin Capabilities (`/admin`):**
  - Command Centre metrics (`patients`, `doctors`, `active_prescriptions`, `failed_workflows`, `appointments`, `pharmacies`, `emails_sent`), **Run Agent Workflow**, due reminder dispatch, and self-healing trigger.
  - **AI Runtime Switch:** Switch live between **Online (Gemini API Key)** and **Local (Ollama)** (`GET/POST /api/admin/llm-mode`).
  - **Physical Verification Panel:** Approve or deactivate doctors/pharmacies with mandatory license reference & interview notes.
  - **Email Governance Console:** Manage 6 mailboxes, toggle the 36-cell Sender→Recipient matrix, inspect 10 approved templates & inbound logs, and run live policy dry-run tests (`POST /api/admin/email-governance/test-authorize`).
  - **Accounts, Audit & Outbox:** User CRUD + suspend (blocks suspending/deleting last active admin), task retry, full `email_outbox`, and filterable `audit_log` + CSV export.
- **Service Bot (`bot`):** Authenticates exclusively via `X-Bot-Key` for automated worker/chat orchestration; denied admin, prescription, or user-management endpoints.

### Role-Permission Matrix (Verified Against FastAPI Dependencies)

| Resource / Action | Patient | Doctor | Pharmacist | Lab Tech | Admin | Bot (`X-Bot-Key`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Self-Register / Login / Profile (`me`) | Own | Own | Own | Own | Own | Disabled Login |
| Smart Doctor Matching & Slot View | Read | Read | — | — | Read | Read |
| Slot Create / Delete | — | Own | — | — | — | — |
| Book Appointment / Approve or Decline Proposal | Own | — | — | — | Approve/Decline | Propose Only |
| Clinical Notes, Prescriptions & Amendments | Read Own Rx | Treating Doctor | — | — | View Metadata | Never |
| Consent Creation (`POST /consent/request`) | — | Verified Dr | — | — | Yes | Never |
| Consent Decision (`APPROVE` / `DENY`) | Own Rx | — | — | — | Yes | Never |
| Approved Rx Order Fulfilment & Stock CRUD | Read Own | — | Approved Only | — | View | Never |
| Sample Collections & Lab Report Verification | Upload Own | Order/Review | — | Assigned Only | All | Never |
| Private Report Download (`GET /reports/{id}/download`) | Own | Treating Dr | — | Assigned Tech | All | Never |
| Smart Reminders & Adherence Logs | Own | Assigned Alerts | — | — | All | Scheduled Dispatch |
| Admin Verification Onboarding & Email Matrix | — | — | — | — | Full Control | Never |
| AI LLM Switch, Audit CSV Export & Self-Heal | — | — | — | — | Full Control | Worker Only |

---

<a id="part-4"></a>
## Part 4 — Complete End-to-End Workflows (Approved Scope)

> **Scope Note:** In accordance with the Master Update (`38587ea`), emergency response and ambulance UI workflows were **removed from the product scope** and are omitted from active user workflows below.

### Workflow A — Patient Onboarding
1. **Initiator:** New patient on `/register` (`POST /api/auth/register`).
2. **Backend Validation:** Validates unique email, password length (`>= 8`), hashes password with `bcrypt`, generates sequential `P###` entity ID, assigns default treating doctor `D001`, inserts into `patients`, `users`, and `medical_profiles`.
3. **Notification & UI:** Fires non-threaded welcome email via `send_email(..., sender_role="system")`, issues HS256 JWT (`setSession()`), and routes to `/patient`.
4. **Failure Path:** Duplicate email returns `HTTP 409`; weak password or malformed email returns `HTTP 422` without clearing form inputs.

### Workflow B — Doctor Assignment & Consultation Booking
1. **Initiator:** Patient searches doctors in `/patient` (`GET /api/doctors/match?specialty=&location=&language=`) or chats with `doctor_agent`.
2. **Deterministic Matching Logic (`patients.py` & `agents.py`):** Starts at score `100` (API) / `0` (agent tool), adds `+30` for city match, `+25` for language match, `+15` for specialty substring match, adds `+5` for high urgency, subtracts `workload * 5`, and penalizes `-20` when zero unbooked slots exist.
3. **Booking Flow:** Clicking a free slot (`POST /api/appointments/book`) marks `slots.is_booked = 1`, inserts a `confirmed` task in `tasks`, schedules an `appointment_reminder` or `opd_reminder` task, generates a demo Meet URL (`https://meet.google.com/heal-<slot>`), and dispatches confirmation email. If booked via AI chat, `propose_booking` writes `status='proposed'` → `validate_proposals()` moves it to `awaiting_approval` until patient clicks **Approve**.

### Workflow C — Digital Prescription Lifecycle
1. **Initiator:** Patient's treating doctor on `/doctor` (`POST /api/doctor/prescriptions`).
2. **Validation:** `submit_doctor_order()` confirms `patient.treating_doctor_id == doctor.linked_entity_id`; otherwise rejects with `HTTP 403` and logs `doctor_order_rejected`.
3. **Storage & Versioning:** Creates active `tasks` row (`type='prescription'`), stores structured dosage/frequency/duration/strength/warnings JSON in `payload`, creates `version=1` in `prescription_versions`, emails patient (`sender_role="doctor"`), and supports later tracked amendments (`POST /api/doctor/prescriptions/{task_id}/amend` incrementing `version`).

### Workflow D — Pharmacy Consent (`APPROVE` vs. `DENY`)
![Figure 09 — Prescription & Pharmacy Consent Sequence](HealSync_AI_Architecture_Diagrams/09_rx_pharmacy_consent_sequence.svg)

1. **Trigger:** `POST /api/continuity/consent/request` verifies doctor onboarding approval (`onboarding_verifications.status == 'approved'`), creates a 24-byte `secrets.token_urlsafe(24)` token with `expires_hours` (default `48h`, max `168h`), saves `prescription_consents` with `decision='pending'`, and emails the patient with subject **`Your Prescription — HealSync AI Pharmacy Service`**.
2. **Patient Approves (`APPROVE`):** `POST /api/continuity/consent/{rx_id}/respond` verifies patient identity (`linked_entity_id == patient_id`), token (if provided), and expiry (`HTTP 410` if expired). Selects an **Admin-verified** pharmacy from `onboarding_verifications WHERE entity_type='pharmacy' AND status='approved'`, updates `decision='approved'`, `order_status='Pending'` (or `'No Verified Pharmacy Available'` if none), and logs audit event `rx_pharmacy_consent_approved`.
3. **Patient Denies (`DENY`):** Sets `decision='denied'`, clears `matched_pharmacy_id`, sets `order_status='Declined'`, and logs `rx_pharmacy_consent_denied`. Because `GET /api/continuity/consent` for pharmacists strictly filters `WHERE decision = 'approved'`, **denied or pending prescriptions are never visible to any pharmacy**.
4. **Fulfilment Progression:** Pharmacies advance approved consent orders through `{Pending, Accepted, Rejected, Processing, Dispatched, Delivered}` via `POST /api/continuity/consent/{rx_id}/order-status` (or legacy confirmed `pharmacy_order` tasks via `PATCH /api/pharmacy/orders/{task_id}/status`).

### Workflow E & F — Diagnostic Services & Private Report Management
![Figure 11 — Home Diagnostics & Private Lab Report Workflow](HealSync_AI_Architecture_Diagrams/11_diagnostic_workflow_diagram.svg)

1. **Doctor Test Order (`POST /api/doctor/test-orders`):** Treating doctor orders a lab test; when `request_home_collection=True`, backend matches an available technician in `technicians` by city (`area LIKE %city%`) and writes `collection_assignments`.
2. **Technician Visit (`/lab`):** Technician updates collection status (`assigned` → `accepted` → `sample_collected` → `processing` → `completed` / `cancelled`).
3. **Upload & Storage (`POST /api/reports/upload`):** Validates extension (`.pdf`, `.jpg`, `.jpeg`, `.png`) and size (`<= 10 MB`), generates unique `RF_XXXXXXXX` ID, writes binary safely into `private_uploads/`, and inserts rows in `labs` + `report_files`.
4. **Verification & Download:** Lab tech marks `lab_verified = 1` (`POST /api/lab/reports/{lab_id}/verify`), Doctor marks reviewed (`POST /api/doctor/reports/{lab_id}/review`), and authorized downloads flow strictly through `GET /api/reports/{lab_id}/download` gated by `ensure_patient_access()`.

### Workflow G — Smart Reminder System & Voice Escalation
![Figure 10 — Smart Reminders, Adherence Tracking & Voice Sequence](HealSync_AI_Architecture_Diagrams/10_reminder_adherence_sequence.svg)

1. **Scheduled Dispatch:** Appointments, delivered pharmacy orders, and `followup_agent` create `scheduled` reminder tasks (`appointment_reminder`, `medicine_reminder`, `opd_reminder`, `reminder`). `backend/worker.py` calls `send_due_reminders()` every 30s (in current dev daemon; default `--interval 60`), transitioning sent tasks from `scheduled` → `sent` to prevent duplicates.
2. **Patient Interaction (Two Complementary Flows):**
   - **Continuity 4-Option Responses (`POST /api/continuity/reminders/respond`):** Records `Taken`, `Not Taken`, `Remind Me Later`, or `Need Help` with timestamp into `reminder_responses`.
   - **Adherence Escalation (`POST /api/adherence/respond`):** Records `YES`, `NO`, or `IGNORE` in `adherence_logs`. **Two consecutive `NO`/`IGNORE` entries for the same medicine** set `escalated = 1`, invoke `run_sarvam_voice_demo()` to generate a Hindi/English `.wav` + `.txt` transcript, email the audio **only to the patient**, and email a **text-only** non-adherence alert to the treating doctor.

### Workflow H — Recovery Check-Ins & Care Gaps
- Patients submit free-text updates via `POST /api/recovery/checkins` (or `adherence_agent`).
- `submit_recovery_checkin()` uses LLM JSON classification (falling back deterministically to `_heuristic_checkin()`) to assign `trend` (`Improving` | `Same` | `Worse`), `severity` (`Mild` | `Moderate` | `Severe`), `residual_symptom`, and `follow_up`, while preserving `raw_text` verbatim.
- `Worse` or `Severe` trends automatically surface as `HIGH`/`CRITICAL` alerts in **HealSync Pulse** (`/api/pulse/alerts`) and Care Gap Detection (`/api/pulse/care-gaps`) for the treating doctor and patient.

### Workflow I — Feedback & Moderation *(Classified: Not Implemented)*
- **Audit Finding:** No patient feedback submission API, moderation queue, or database table exists in the current codebase. Documented in Part 16 as a Short/Medium-Term enhancement proposal.

### Workflow J — Admin Physical Verification & Onboarding
1. **Initiator:** Admin on `/admin` → `Onboarding & Verify` tab (`POST /api/continuity/verifications/approve`).
2. **Deterministic Gate:** API returns `HTTP 400` unless both `credentials_ref` (license/registration number) and `interview_notes` (in-person interview evaluation) are non-empty strings.
3. **Persistence & Audit:** Upserts `onboarding_verifications` (`status='approved'`, `verified_by=admin_user_id`), logs `doctor_verification_approved` / `pharmacy_verification_approved` in `audit_log`, and unlocks consent/order routing. Admin can deactivate accounts anytime via `POST /api/continuity/verifications/deactivate`.

---

<a id="part-5"></a>
## Part 5 — Complete Technology Stack Inventory & Trade-Off Analysis

All versions below were verified directly from `frontend/package.json`, `requirements.txt`, `python3 --version`, `node -v`, and `docker-compose.yml`.

### Verified Stack Inventory

| Category | Technology | Exact Version | Purpose & Where Used | Selected Over Alternatives Because |
| :--- | :--- | :--- | :--- | :--- |
| **Frontend Framework** | Next.js (App Router, Turbopack) | `16.5.3` | Multi-portal SSR/static shell (`/`, `/login`, 5 portals) | Zero-config static export + clean React Server/Client boundary vs Vite SPA |
| **UI Runtime** | React & React DOM | `19.3.1` | Interactive dashboards, portals, React Bits components | Ecosystem standard + React 19 concurrent readiness |
| **Language (FE)** | TypeScript | `^5` | Type safety (`api.ts`, portal state, `.d.ts` wrappers) | Prevents API payload drift across 5 distinct role portals |
| **Styling** | Tailwind CSS | `^4.3.3` | Utility styling + `@custom-variant dark` token theme | Rapid consistent layout without fighting heavy CSS-in-JS |
| **Icons** | `lucide-react` & `@hugeicons/react` | `^1.97.0` / `^1.1.11` | Clinical UI icons + React Bits primitives (`GlideSelect`, `BellToggle`) | Crisp tree-shakeable SVGs |
| **Animations** | `gsap` & `framer-motion` | `^3.15.1` / `^15.0.4` | `StaggeredMenu`, `TextLoop`, `FlipCard`, `BellToggle` | Smooth GPU transforms without custom spring math |
| **Backend Runtime** | Python | `3.12.3` | Core `mediconnect/` engine + FastAPI server | Preserves existing Python AI/email/rule engine seamlessly |
| **API Framework** | FastAPI + Uvicorn | `>=0.115.0` / `>=0.30.0` | REST endpoints, OpenAPI `/docs`, middleware guards | Native Pydantic validation + Dependency Injection RBAC |
| **Validation** | Pydantic | `>=2.7.0` | Request body & query constraint enforcement | Automatic `422` validation before touching SQLite |
| **Security** | `PyJWT` & `bcrypt` | `>=2.8.0` / `>=4.1.0` | HS256 JWT tokens + salted password hashes | Stateless verified sessions + proven password stretching |
| **Database (Local)** | SQLite 3 (`sqlite3` stdlib) | Built-in Python `3.12` | `healsync.db` (32 tables, zero external DB setup) | Instant zero-friction onboarding & deterministic tests |
| **Database (Compose Target)** | PostgreSQL | `16-alpine` (Compose) | Defined in `docker-compose.yml` *(adapter pending)* | Production concurrency target once adapter replaces `sqlite3` calls |
| **LLM Integration** | Stdlib `urllib.request` OpenAI Client | Zero-dep (`llm.py`) | Calls Gemini OpenAI-compat endpoint OR local Ollama | Swappable endpoint via env/Admin toggle without SDK lock-in |
| **Email Transport** | Stdlib `smtplib` + `imaplib` | Built-in Python `3.12` | Role-based TLS SMTP dispatch & SSL IMAP inbox polling | Full control over `Message-ID`, `In-Reply-To`, CR/LF sanitization |
| **Voice TTS** | Sarvam API (`bulbul:v2`) + `edge-tts` / `gTTS` | `edge-tts>=6.1.0`, `gTTS>=2.5.0` | Multilingual Hindi/English spoken `.wav`/`.mp3` nudges | Real human neural speech even when Sarvam quota is unavailable |
| **Testing** | `pytest` + `httpx` | `9.2.0` / `>=0.27.0` | 20 automated unit & FastAPI integration tests | Fast zero-mock end-to-end API + rule verification |
| **Containers** | Docker & Docker Compose | `docker-compose.yml` | Multi-service packaging (`postgres`, `backend`, `worker`, `frontend`) | Reproducible multi-process startup |

---

<a id="part-6"></a>
## Part 6 — System Architecture Blueprint

HealSync AI follows a **four-tier layered architecture** designed so the frontend never holds business logic, AI agents never write confirmed records, and external services degrade transparently.

![Figure 03 — Overall Layered System Architecture](HealSync_AI_Architecture_Diagrams/03_system_architecture_diagram.svg)

### Layer Responsibilities
1. **Presentation Layer (`frontend/src/`):** Renders public landing, login/registration, and 5 role workspaces. Maintains single-flight `useRef` request locks, Bearer JWT storage (`localStorage`), auto-redirect on `HTTP 401`, and Light/Dark/System themes. **Zero clinical authorization logic lives here.**
2. **API, Security & Guardrail Layer (`backend/`):** Terminates REST calls on `:8000`, validates CORS & JSON bodies, enforces global `HTTP 409` idempotency (`app.py`), checks JWT revocation + RBAC + patient ownership (`auth.py`), and delegates business work to `mediconnect/`.
3. **Deterministic Core & Multi-Agent Engine (`mediconnect/`):** Houses `rules.py`, `agents.py`, `email_policy.py`, `email_router.py`, `notifications.py`, `inbox.py`, `adherence.py`, `voice.py`, and `healing.py`.
4. **Persistence & External Services Layer:** Stores 32 relational tables in `healsync.db`, binary lab files in `private_uploads/`, voice previews in `voice_demos/`, and communicates over HTTPS/TLS with Gemini/Ollama, Gmail SMTP/IMAP, and Sarvam AI.

![Figure 05 — Cross-Role Operational Swimlane Workflow](HealSync_AI_Architecture_Diagrams/05_role_based_workflow_diagram.svg)

![Figure 08 — API Request Lifecycle, Double-Submit Guard & Async Worker](HealSync_AI_Architecture_Diagrams/08_api_communication_diagram.svg)

---

<a id="part-7"></a>
## Part 7 — AI Agent Architecture: Deep Technical Breakdown

### Hierarchical Orchestration Model
`mediconnect/agents.py::build_medi_connect_agent()` builds **`master_agent`** (`memory_window=10`, `max_steps=8`) connected via OpenAI-compatible JSON tool calling (`mediconnect/llm.py::ToolAgent`) to **6 specialized sub-agents** *(note: the module docstring conservatively states 5, while 6 tools are actually registered)*:

![Figure 06 — AI Agent Orchestration & Proposal-Only Safety Architecture](HealSync_AI_Architecture_Diagrams/06_ai_agent_orchestration_diagram.svg)

### Agent Reference Table

| Agent Name | Objective | Available Tools | Writes To DB | Safety / Validation Constraint |
| :--- | :--- | :--- | :--- | :--- |
| **`master_agent`** | Route patient queries, preserve `patient_id` & `session_id` | Delegates to the 6 sub-agents below | None directly | Never diagnoses, prescribes, or confirms bookings |
| **`doctor_agent`** | Smart doctor matching & booking proposals | `find_doctors`, `find_doctor_slots`, `propose_booking` | `tasks` (`status='proposed'`) | Booking requires free slot; validated by `rules.py` |
| **`pharmacy_agent`** | Stock lookup & order proposals | `check_stock`, `list_doctor_prescriptions`, `propose_pharmacy_order` | `tasks` (`status='proposed'`) | Rejected unless active doctor prescription + sufficient stock exist |
| **`diagnostic_agent`** | Technician discovery & home collection proposals | `find_nearest_technician`, `list_doctor_test_orders`, `propose_sample_collection` | `tasks` (`status='proposed'`) | Rejected unless active doctor `test_order` exists |
| **`report_agent`** | Share verified lab results | `list_reports`, `propose_report_share` | `tasks` (`status='proposed'`) | Rejected if `lab_verified == 0` or target != `treating_doctor_id` |
| **`followup_agent`** | Schedule appointment/medicine/OPD/followup emails | `schedule_reminder` | `tasks` (`status='scheduled'`) | Cannot insert medical advice; due emails processed by worker |
| **`adherence_agent`** | Record dose logs & recovery updates | `record_medicine_adherence`, `submit_recovery_update` | `adherence_logs`, `recovery_checkins` | Calls deterministic escalation & heuristic/LLM classification |
| **Healing Fix Agent** *(Standalone in `healing.py`)* | Choose 1 allowed remediation JSON action | Structured JSON choice (`_choose_fix`) | Updated by `run_healing_cycle` | `guard_decision()` rejects any action not in `ctx['allowed']`, falling back to `alert_admin` |

### AI vs. Deterministic Rules Split
- **Performed by AI (`ToolAgent`):** Intent classification in chat, converting natural language relative times (`"tomorrow at 9am"`) into tool calls, selecting between allowed recovery actions (`_choose_fix`), and summarizing unstructured recovery check-ins into `Improving` / `Same` / `Worse`.
- **Enforced by Deterministic Python Code:**
  - `validate_proposals(conn, session_id)` checks database foreign keys, slot availability (`is_booked == 0`), active prescriptions, live stock decrement headroom, `lab_verified == 1`, treating doctor match, and `dedupe_key` uniqueness—transitioning valid proposals to `awaiting_approval` and invalid ones to `rejected`.
  - `authorize_email_send()` blocks arbitrary recipients before SMTP dispatch regardless of LLM prompt text.
  - `submit_doctor_order()` blocks prescriptions unless `doctor_id == patient.treating_doctor_id`.
  - Retry loops in `mediconnect/llm.py` retry 3 times on HTTP `429`/`503` and transient network exceptions (`URLError`, `RemoteDisconnected`, `ConnectionResetError`, `TimeoutError`).

---

<a id="part-8"></a>
## Part 8 — Complete Database Documentation (32 SQLite Tables)

Inspection of live `healsync.db` confirms **32 tables**: **12 core domain tables** from `mediconnect/db.py`, **10 platform tables** from `backend/schema.py`, **5 email governance tables** from `mediconnect/email_policy.py`, **3 continuity workflow tables** from `backend/routers/continuity.py`, **1 alert acknowledgement table** from `backend/routers/pulse.py`, and **`platform_settings`** from `backend/routers/admin.py`.

![Figure 07 — SQLite Database Entity-Relationship Architecture](HealSync_AI_Architecture_Diagrams/07_database_er_diagram.svg)

### Core `mediconnect` Tables (12)

| Table | Primary Key | Key Columns & Purpose | Live Seed/Demo Example |
| :--- | :--- | :--- | :--- |
| `patients` | `id` (`patient_id` UNIQUE) | `name`, `email`, `treating_doctor_id`, `location`, `language`, emergency contacts | `P002`, `Priya Nair`, `priya@example.com`, `D002` |
| `doctors` | `id` (`doctor_id` UNIQUE) | `name`, `specialty`, `email`, `location`, `languages`, `workload`, `opd_schedule`, `qualification`*, `bio`* | `D002`, `Dr. Rohan Verma`, `Cardiology`, `Bengaluru` |
| `slots` | `id` (`slot_id` UNIQUE) | `doctor_id`, `slot_time`, `visit_type` (`teleconsultation`/`opd`), `is_booked` | `S003`, `D002`, `2027-01-02 14:30`, `0` |
| `stock` | `id` | `pharmacy_id`, `pharmacy_name`, `pharmacy_email`, `medicine`, `quantity` | `PH001`, `CityCare Pharmacy`, `Paracetamol 500mg`, `20` |
| `technicians` | `id` (`tech_id` UNIQUE) | `name`, `area`, `available` | `TECH01`, `Ravi Patil`, `Mumbai`, `1` |
| `labs` | `id` (`lab_id` UNIQUE) | `patient_id`, `treating_doctor_id`, `test_name`, `lab_verified`, `summary` | `L001`, `P001`, `D001`, `Complete Blood Count`, `1` |
| `tasks` | `id` (`task_id` UNIQUE) | `session_id`, `patient_id`, `doctor_id`, `type`, `status`, `summary`, `payload` (JSON), `deadline`, `dedupe_key`, `failure_type`, `attempts` | `T_PRESC_1`, `prescription`, `active` |
| `adherence_logs` | `id` | `created_at`, `patient_id`, `medicine`, `response` (`YES`/`NO`/`IGNORE`), `reason`, `escalated` | `P001`, `Paracetamol 500mg`, `YES`, `0` |
| `recovery_checkins` | `id` | `created_at`, `patient_id`, `raw_text`, `trend`, `residual_symptom`, `severity`, `follow_up` | `P001`, `Improving`, `Mild` |
| `sponsorship_pool` | `id` | `created_at`, `sponsor_patient_id`, `amount`, `beneficiary_patient_id` | `P001`, `250.0`, `P002` |
| `email_outbox` | `id` | `created_at`, `sender_role`, `sender_email`, `recipient`, `subject`, `body`, `category`, `delivery_status` | `system`, `sent_smtp` |
| `audit_log` | `id` | `created_at`, `actor`, `action`, `entity`, `details` (append-only trail) | `doctor:USR_DOC_1`, `doctor_order_created` |

*(Columns marked `*` on `doctors` are added safely on startup via `_ensure_doctor_extra_columns()` in `backend/schema.py`.)*

### Additive Platform, Governance & Continuity Tables (20)

| Group | Table | Key Schema & Purpose |
| :--- | :--- | :--- |
| **Auth & Users** | `users` | `user_id` UNIQUE, `email` UNIQUE, `role`, `password_hash`, `linked_entity_id`, `status`, `phone`, `notification_prefs` |
| | `revoked_tokens` | `jti` PK, `revoked_at` — invalidates logged-out JWTs |
| | `password_reset_tokens` | `token` PK, `user_id`, `expires_at`, `used` |
| | `account_deletion_requests` | `request_id` UNIQUE, `user_id`, `reason`, `status` |
| **Clinical Extensions** | `medical_profiles` | `patient_id` PK, `medical_history`, `allergies`, `current_symptoms`, `blood_group` |
| | `clinical_notes` | `note_id` UNIQUE, `patient_id`, `doctor_id`, `appointment_task_id`, `note_text` |
| | `prescription_versions` | `version_id` UNIQUE, `task_id`, `version`, `doctor_id`, `patient_id`, `payload`, `change_reason` |
| | `report_files` | `file_id` UNIQUE, `lab_id`, `patient_id`, `stored_path`, `original_name`, `mime_type`, `size_bytes`, `reviewed_by_doctor` |
| | `collection_assignments` | `task_id` PK, `tech_id`, `status`, `scheduled_time`, `updated_at` |
| **Continuity Workflows** | `onboarding_verifications` | `UNIQUE(entity_type, entity_id)`, `status`, `credentials_ref`, `interview_date`, `interview_notes`, `verified_by` |
| | `prescription_consents` | `rx_id` UNIQUE, `token` UNIQUE, `patient_id`, `doctor_id`, `decision`, `matched_pharmacy_id`, `order_status`, `expires_at` |
| | `reminder_responses` | `reminder_id`, `patient_id`, `medicine`, `response` (`Taken`/`Not Taken`/`Remind Me Later`/`Need Help`), `note`, `responded_at` |
| **Email Governance** | `email_mailboxes` | `mailbox_id` PK (`ADMIN`, `SYSTEM_AGENT`, `MEDICAL_AGENT`, `PHARMACY_AGENT`, `LAB_AGENT`, `PATIENT_DEFAULT`), `self_email_policy`, `active` |
| | `email_permission_matrix` | Composite PK `(sender_role, recipient_role)`, `allowed`, `constraint_note`, `allowed_categories` (36 rows) |
| | `email_templates` | `template_key` PK (10 templates), `title`, `subject_template`, `body_template`, `category` |
| | `email_inbound_log` | `message_id` UNIQUE, `sender_email`, `routed_role`, `routed_mailbox`, `ref_id`, `ack_sent`, `reply_sent`, `status` |
| | `email_config_audit` | Logs Admin edits to mailboxes, permission rules, and templates |
| **Monitoring & Legacy** | `pulse_acknowledgements` | Composite PK `(alert_id, user_id)`, `acknowledged_at` |
| | `platform_settings` | `key` PK, `value` — persists Online/Local LLM mode defaults |
| | `ambulance_requests` | Legacy compatibility table retained from pre-Master Update schema (`status` lifecycle); UI workflows removed |

### Indexes & Transactions
- **Indexes Implemented:** `idx_tasks_patient_status (patient_id, status)`, `idx_tasks_type_status (type, status)`, `idx_audit_created (created_at)`, `idx_users_role (role)`, plus SQLite automatic unique indexes on `PRIMARY KEY` and `UNIQUE` columns.
- **Connection Pattern:** `get_db()` opens a scoped SQLite connection via `init_platform_db()`, runs explicit `conn.commit()` on writes, and closes safely in `finally`.

---

<a id="part-9"></a>
## Part 9 — API & Codebase Developer Guide

> For all **92 live HTTP operations** with parameters and Pydantic request schemas, see the companion [`HealSync_AI_API_Reference.md`](HealSync_AI_API_Reference.md).

### Project Folder Map
```text
/home/furatixx/Desktop/HealthCare
├── backend/
│   ├── app.py                   # FastAPI init, CORS, global HTTP 409 lock, router wiring
│   ├── auth.py                  # JWT, bcrypt, rate limiting, RBAC, ensure_patient_access()
│   ├── config.py                # .env loader & /api/health truthful integration map
│   ├── schema.py                # 10 additive platform tables, migrations & demo seed accounts
│   ├── worker.py                # Periodic daemon: reminders, IMAP auto-reply, self-healing
│   └── routers/                 # 10 route modules (84 paths total)
├── mediconnect/                 # Preserved local AI & workflow core
│   ├── agents.py                # master_agent + 6 sub-agents
│   ├── llm.py                   # OpenAI-compatible HTTP client with 3x retries
│   ├── rules.py                 # validate_proposals, approve_task, orders, delivery
│   ├── db.py                    # Original 12 tables + demo clinical seeds + log_audit()
│   ├── email_policy.py          # authorize_email_send() + 36-cell permission matrix
│   ├── email_router.py          # classify_and_route_email() regex router
│   ├── email_templates.py       # 10 parameterized templates
│   ├── notifications.py         # Policy-checked SMTP, anti-threading IDs, due reminders
│   ├── inbox.py                 # IMAP polling + dedupe + ack + agent reply
│   ├── adherence.py             # Dose tracking + voice escalation + recovery check-ins
│   ├── voice.py                 # Sarvam bulbul:v2 TTS -> edge-tts -> gTTS -> tone WAV
│   └── healing.py               # Overdue/failed task detection + guarded fix selection
├── frontend/src/
│   ├── app/                     # Next.js App Router pages (/, /login, /register, 5 portals)
│   ├── components/              # PortalShell, PulsePanel, ContinuityWidgets, ThemeProvider, React Bits
│   └── lib/api.ts               # Hostname-aware fetch wrapper + Bearer JWT + 401 handler
├── tests/                       # 5 pytest modules (20/20 passing)
├── docs/                        # Master & Quick-Start PDFs, Diagrams, API Reference, Audit
├── docker-compose.yml           # Compose orchestration (postgres, backend, worker, frontend)
└── .env.example                 # Safe environment variable reference
```

### Beginner Code-Reading Path (How a Request Travels End-to-End)
1. **Start at `backend/app.py`:** Notice startup initialization (`init_platform_db`) and the global `global_double_submit_guard` middleware.
2. **Trace `frontend/src/lib/api.ts`:** `apiFetch("/api/patients/me/dashboard")` attaches `Authorization: Bearer <token>` and redirects to `/login` automatically on `HTTP 401`.
3. **Follow `backend/auth.py`:** `require_roles("patient")` decodes JWT, verifies `revoked_tokens`, checks active status, and passes `user` dict into the route handler.
4. **Inspect `mediconnect/rules.py` & `agents.py`:** See how routes reuse preserved functions like `submit_doctor_order()`, `validate_proposals()`, and `approve_task()`, then commit via `conn.commit()` and log via `audit_actor()`.

---

<a id="part-10"></a>
## Part 10 — Email Governance, Notifications & Voice Engine

![Figure 12 — Role-Based Email Governance, Dispatch & Smart Reply Flow](HealSync_AI_Architecture_Diagrams/12_email_notification_flow.svg)

### Role-Based Email Governance (`mediconnect/email_policy.py`)
Every call to `send_email()` in `mediconnect/notifications.py` executes **`authorize_email_send(conn, sender_role, recipient, context)`** before touching SMTP:
1. **Header Sanitization:** `sanitize_header()` strips `\r` / `\n` to defeat SMTP header injection.
2. **Mailbox Validation:** Verifies sender mailbox is registered (`email_mailboxes`) and `active == 1`, `can_send == 1`.
3. **Recipient Resolution & Allowlist (`36` role pairs):** Resolves recipient role from `patients`, `doctors`, `stock`, or `email_mailboxes`. Rejects unregistered external addresses and verifies `email_permission_matrix.allowed == 1` (e.g., patients **cannot** email other patients).
4. **Self-Email Policy Guard:** Blocks self-email by default; `doctor` (`MEDICAL_AGENT`) permits self-email **only** when `context['emergency_reason']` deterministically matches `ALLOWED_SELF_EMAIL_EMERGENCIES` (`critical_delivery_failure`, `emergency_workflow_alert`, `emergency_recovery_event`) — LLMs cannot self-declare emergencies.
5. **120-Second Content Deduplication:** Prevents flood loops by comparing `email_outbox` recent hashes.

### Display Names, Non-Threading & Smart Replies
- **Friendly Display Headers:** `ROLE_DISPLAY_NAMES` formats `From:` as `Doctor | HealSync AI <...>`, `Pharmacy | HealSync AI <...>`, `System Support | HealSync AI <...>`, `Admin Desk | HealSync AI <...>`, `Diagnostics Lab | HealSync AI <...>`.
- **Independent Notifications vs. Replies:** Standalone notifications append `[HS-XXXXX]` and `X-Entity-Ref-ID` with fresh `Message-ID` so Gmail does not collapse separate alerts into one thread. Legitimate replies keep the original subject and set `In-Reply-To` + `References`.
- **Credential Fallback:** Role SMTP (`DOCTOR_SMTP_*`, `PHARMACY_SMTP_*`) falls back transparently to `SMTP_*` (`mediconnect.system.agent@gmail.com`) with `Reply-To` set to the role address if a role app password is unset/invalid. Lab emails route via System Agent unless `LAB_USE_DIRECT_SMTP=true`.
- **Inbound Routing (`email_router.py` + `inbox.py`):** Polls IMAP SSL (`30s` timeout, 2 retries), skips own/noreply senders, deduplicates on `Message-ID` in `email_inbound_log`, deterministically routes to **1 team** (`admin`, `pharmacy`, `doctor`, or `system`), sends `auto_acknowledgement`, runs `master_agent` + `validate_proposals()`, and replies in-thread.

### Sarvam AI & Neural TTS Pipeline (`mediconnect/voice.py`)
1. Selects Hindi or English script from `VOICE_SCRIPTS` based on `patients.language`.
2. Attempts `POST https://api.sarvam.ai/text-to-speech` (`model="bulbul:v2"`, `speaker="meera"`, `hi-IN`/`en-IN`) when `SARVAM_API_KEY` is set.
3. On API error or missing quota (e.g., current dev key returns `HTTP 402`), transparently falls back to **`edge-tts`** (`hi-IN-SwaraNeural` / `en-IN-NeerjaNeural`) → **`gTTS`** → offline 523.25 Hz WAV (`_write_demo_wav`), converting MP3 to 16 kHz mono WAV when `ffmpeg` is available.
4. **Strict Delivery Boundary:** Generated `.wav` audio files are attached **only** to patient emails; doctors receive text-only non-adherence notices.

---

<a id="part-11"></a>
## Part 11 — UI/UX Architecture, Design Tokens & Live Interface Tour

### Design System Alignment Notice
> **Truth Audit:** While early V2 documentation (`V2_AUDIT_REPORT.md`) specified *Clinical Evergreen* (`#123B35`, `#1D5147`, `#4C8A7B`, `#F7F6F0`) for the app, the live Next.js interface (`frontend/src/app/globals.css`) was refined to a high-contrast editorial **Warm Ivory & Deep Navy / Terracotta Coral** theme with **Sage Green**, **Warm Gold**, and **Midnight Navy Dark Mode**—while this PDF handbook preserves the requested *Clinical Evergreen* editorial document identity.

### Live Frontend Design Tokens (`globals.css` & `layout.tsx`)
- **Light Mode Tokens:** Background `#FAF8F5`, Surface `#FFFFFF`, Secondary `#F1EDE6`, Primary Navy `#0F172A` / `#1B3B6F`, Accent Coral `#E05A47`, Sage Green `#2E8B67`, Gold `#E6B43C`, Muted Ink `#5C6470`.
- **Dark Mode Tokens (`html.dark`):** Midnight Navy `#0F141E` canvas, `#171E2C` surface, `#20293A` muted surface, `#F7F4EF` primary ink, `#A9B0BE` muted text, `#2B3548` borders.
- **3-State Theme Engine (`ThemeProvider.tsx` + `FOUC_SCRIPT`):** Supports **Light**, **Dark**, and **System Default** (live `matchMedia` listener) persisted via `localStorage("healsync_theme")`, applied synchronously before first paint in `layout.tsx` to eliminate FOUC.
- **Editorial Typography Pairing:** Headings in **Cormorant Garamond** (`h1, h2, h3, .hs-font-heading`), descriptions in italic serif (`.hs-font-desc`), labels/eyebrows in wide-tracked **Plus Jakarta Sans** (`.hs-font-label`), and tabular identifiers in **JetBrains Mono**.
- **Interactive React Bits & Micro-Interactions:**
  - `StaggeredMenu` (left-anchored GSAP slide-out drawer on landing), `Antigravity` particle canvas, `DepthText` 3D typography, `TextLoop` crossed draggable wave ribbon, `ReflectiveCard` patient Continuity Passport card, `WorkflowShowcase` 8-stage hover accordion, `AgentRelay` (`HealSyncWorkflowRelay.tsx`) interactive dispatch diagram, `FlipCard` 5-role portal cards, `BellToggle` ringing Pulse/reminder buttons, `GlideSelect` gliding role/status menus, `GlidingSidebarNav` travelling hover & active pills inside `PortalShell.tsx`, and portaled auto-dismiss `Toast` + `Escape`-closable modals.

### Live Captures From Running Application

![Live Landing Page (Light Editorial Theme)](screenshots/landing_light.png)

![Live Workflow Diagram & AgentRelay Routing](screenshots/landing_relay.png)

![Live 5 Role Portals FlipCard Grid](screenshots/landing_portals.png)

![Live Patient Portal Workspace](screenshots/portal_patient.png)

![Live Doctor Portal Workspace](screenshots/portal_doctor.png)

![Live Pharmacy Fulfilment Workspace](screenshots/portal_pharmacy.png)

![Live Lab Technician Workspace](screenshots/portal_lab.png)

![Live Admin Command Centre Workspace](screenshots/portal_admin.png)

![Live Landing Page (Midnight Navy Dark Mode)](screenshots/landing_dark.png)

---

<a id="part-12"></a>
## Part 12 — Security, Privacy & Responsible Healthcare Technology

![Figure 13 — Authentication, Session Revocation & RBAC Isolation](HealSync_AI_Architecture_Diagrams/13_auth_authorization_diagram.svg)

### Implemented Security Controls
- **Authentication vs. Authorization:** Authentication (`POST /api/auth/login`) verifies email + salted `bcrypt` password hash and mints a 24-hour HS256 JWT (`PyJWT`) with unique `jti`. Authorization runs server-side on every request via `get_current_user()` (rejects logged-out `jti` in `revoked_tokens` and suspended accounts with `HTTP 403`), `require_roles(...)`, and `ensure_patient_access()`.
- **Object-Level Patient Data Isolation:**
  - Patients can read/modify only `user.linked_entity_id`.
  - Doctors can read/prescribe/amend **only** patients where `treating_doctor_id == doctor_id`.
  - Pharmacists can read only prescriptions where `prescription_consents.decision == 'approved'`.
  - Lab technicians can access only patients linked via `collection_assignments`.
- **File Upload Hardening (`patients.py`):** Restricts report extensions to `.pdf`, `.jpg`, `.jpeg`, `.png`, enforces a strict **10 MB** size cap (`HTTP 413`), rejects empty uploads, generates random `RF_XXXXXXXX` disk filenames in `private_uploads/` outside public static serving, and logs every download in `audit_log`.
- **API Abuse & Double-Submit Protection:** Auth endpoints enforce in-memory sliding rate limits (`30 requests / 60s`, `HTTP 429`). Global FastAPI middleware prevents accidental double clicks (`HTTP 409` on concurrent/3.5s duplicate mutating requests). Security response headers add `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin`.
- **Secrets Management:** `.gitignore` excludes `.env`, `*.db`, `private_uploads/`, and `voice_demos/`. `email_mailboxes` exposes `smtp_ref`/`imap_ref` names only—never passwords.

### Scope & Compliance Boundaries
- **Not Formally Certified:** HealSync AI implements technical safeguards (RBAC, audit trail, private file storage, consent gating), **not** formal HIPAA, GDPR, or ABDM certification. Formal encryption at rest, KMS secret rotation, WAF rules, and clinical governance audits are required prior to real clinical use.
- **Clinical Support Only:** AI agents are strictly coordination assistants and never replace qualified physician judgment.

---

<a id="part-13"></a>
## Part 13 — Zero-to-Running Local Development Guide

### Prerequisites
- **Python:** `3.12+` (verified `3.12.3`)
- **Node.js & npm:** `Node 20+` (verified `v24.14.1`)
- **Optional CLI Tools:** `ffmpeg` (converts MP3 neural speech into 16 kHz `.wav`), `ollama` (for offline local LLM inference)

### Step-by-Step Local Setup

**1. Clone repository & prepare Python environment** *(run in project root)*:
```bash
git clone <your-private-repo-url> HealSync-AI
cd HealSync-AI
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
*Expected output:* FastAPI, Uvicorn, Pydantic, PyJWT, bcrypt, httpx, pytest, edge-tts, and gTTS install cleanly. *(Optional: run `pip install sarvamai` if testing live Sarvam SDK calls.)*

**2. Configure environment variables** *(run in project root)*:
```bash
cp .env.example .env
# Edit .env with your JWT_SECRET, SMTP_USER / SMTP_PASS (Gmail App Password),
# and LOCAL_LLM_API_KEY (Gemini OpenAI-compat key or 'ollama' for local LLM)
```
> **Run Without External Credentials:** Even if `SMTP_PASS`, `LOCAL_LLM_API_KEY`, or `SARVAM_API_KEY` are blank, the backend boots, SQLite seeds synthetic demo data automatically, emails log safely to `email_outbox` (`logged_local`), and voice previews still generate real speech via `edge-tts`/`gTTS` or offline `.wav` fallback.

**3. Start Backend API** *(Terminal 1, project root)*:
```bash
uvicorn backend.app:app --host 127.0.0.1 --port 8000 --reload
```
*Expected output:* `Uvicorn running on http://127.0.0.1:8000` (`GET /api/health` returns `{"status": "ok"}`; interactive Swagger at `http://127.0.0.1:8000/docs`).

**4. Start Single-Instance Background Worker** *(Terminal 2, project root)*:
```bash
python3 -m backend.worker --interval 30 --enable-inbox --enable-heal
```
*Expected output:* `[worker] Started (interval=30s, db=.../healsync.db)`. Run **only one** worker instance to avoid duplicate IMAP reads or overlapping heals.

**5. Start Frontend Next.js Server** *(Terminal 3, `frontend/`)*:
```bash
cd frontend
npm install
npm run dev
```
*Expected output:* Next.js ready at `http://127.0.0.1:3000`.

### Safe Synthetic Demo Accounts (Local Testing)
*(Never share real personal passwords in documentation. Inspect seeded local demo credentials in `backend/schema.py::DEMO_ACCOUNTS` during local testing.)*

| Role | Seeded Synthetic Demo User | Linked Entity | Portal Route |
| :--- | :--- | :--- | :--- |
| Patient | `Priya Nair` (`priya@healsync.demo`) | `P002` | `/patient` |
| Doctor | `Dr. Rohan Verma` (`rohan@healsync.demo`) | `D002` | `/doctor` |
| Pharmacist | `CityCare Pharmacy` *(configured env/demo)* | `PH001` | `/pharmacy` |
| Lab Technician | `Ravi Patil` *(configured env/demo)* | `TECH01` | `/lab` |
| Admin | `HealSync Admin` *(configured env/demo)* | `ADMIN01` | `/admin` |

---

<a id="part-14"></a>
## Part 14 — Testing, Debugging & Troubleshooting Manual

### Live Verified Test Matrix (2027-01-01 Baseline)
Executed `python3 -m pytest tests/ -v` from `/home/furatixx/Desktop/HealthCare` (**20 passed, 0 failed, 3 deprecation warnings for `@app.on_event` in `backend/app.py` / `httpx` in FastAPI `TestClient`, duration `34.69s`**) and `cd frontend && npx tsc --noEmit && npm run build` (**0 TS errors, 11/11 routes built**).

| Test ID / File | Scenario Verified | Expected Result | Observed Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| `T01` (`test_api.py`) | Health, register, login, logout token revocation | `200/201` auth + `401` after logout | Passed | **PASS** |
| `T02` (`test_api.py`) | End-to-end appointment, Rx, stock, lab, adherence | Complete state & DB persistence | Passed | **PASS** |
| `T03` (`test_api.py`) | Cross-role & cross-patient RBAC isolation | Unrelated actors receive `HTTP 403` | Passed | **PASS** |
| `T04–T06` (`test_continuity_master.py`) | Physical verification gate, Rx consent Approve/Deny, 4-option reminders | Empty notes rejected (`400`); Denied Rx hidden from pharmacy | Passed (3/3) | **PASS** |
| `T07–T09` (`test_email_policy.py`) | Policy matrix, patient->patient block, smart routing & 120s dedupe | Violations blocked; replies routed accurately | Passed (3/3) | **PASS** |
| `T10–T17` (`test_mediconnect.py`) | Treating-doctor gate, agent proposals, reminders, Sarvam voice `.wav`, healing, emergency gate | Validations enforced & real audio generated | Passed (8/8) | **PASS** |
| `T18–T20` (`test_pulse_v2.py`) | Care gaps, Continuity Passport RBAC, Pulse alert acknowledgement | Role-scoped alerts + persistent ack | Passed (3/3) | **PASS** |
| `FE-BUILD` | `npx tsc --noEmit && npm run build` | Clean production bundle, zero errors | 11/11 static pages (`783ms`) | **PASS** |

### Troubleshooting Guide (Grounded in Actual Errors Fixed)

| Symptom | Root Cause | Diagnostic Step | Verified Resolution |
| :--- | :--- | :--- | :--- |
| `ModuleNotFoundError: No module named 'backend'` in pytest | Running bare `pytest` without repo root on `PYTHONPATH` | Run `python3 -c "import backend"` | Run **`python3 -m pytest tests/ -v`** from `/home/furatixx/Desktop/HealthCare` |
| Portal stuck on `"Loading ... workspace..."` after reload | Stale JWT triggers `HTTP 401` or wrong hostname | Inspect Network tab for `/api/...` `401` | Implemented dynamic `API_BASE` + `clearSession()` redirect in `frontend/src/lib/api.ts`; click **Sign in again** |
| AI chat returns `Failed to fetch` / `RemoteDisconnected` | Transient Gemini API connection drop | Check Uvicorn terminal traceback | `mediconnect/llm.py` retries 3x with backoff on `HTTPException`, `ConnectionResetError`, `TimeoutError` |
| Emails appear grouped in one Gmail thread | Identical subjects without unique headers | Inspect `Message-ID` / `Subject` headers | `notifications.py` injects `[HS-XXXXX]` + `X-Entity-Ref-ID` on standalone mail; replies use `In-Reply-To` |
| Double clicks create duplicate adherence entries | Rapid button presses before first request resolves | Check browser network for concurrent POSTs | `app.py` returns `HTTP 409` on <3.5s dupes + frontend `useRef` single-flight locks |
| Sarvam TTS logs `HTTP 402` error | Sarvam API subscription credits exhausted | Check `GET /api/voice/{pid}/audio` or `tts_status` | Automatic fallback to `edge-tts` / `gTTS` neural speech works seamlessly |
| `Ollama` switch warns daemon not running | `ollama` not installed/started locally | `GET /api/admin/llm-mode` shows `ollama_running: false` | Run `curl -fsSL https://ollama.com/install.sh \| sh && ollama pull llama3.2:3b` or toggle back to **Online (API Key)** |

---

<a id="part-15"></a>
## Part 15 — Deployment & Production Architecture

![Figure 14 — Local Runtime vs Docker Compose Deployment Topology](HealSync_AI_Architecture_Diagrams/14_deployment_architecture.svg)

### Readiness Assessment Checklist
**Already Implemented:** Dockerfiles (`Dockerfile.backend`, `Dockerfile.frontend`), `docker-compose.yml` (`postgres`, `backend`, `worker`, `frontend`), `.dockerignore`, CORS allowlist env var (`CORS_ORIGINS`), security HTTP headers, `/api/health` endpoint, append-only `audit_log`, graceful Next.js production build.

**Requires Environment Configuration:** Strong random `JWT_SECRET` (>= 32 bytes), dedicated `BOT_API_KEY`, verified `CORS_ORIGINS` production domain, Gmail App Passwords or transactional SMTP relay (SES/Postmark), TLS reverse proxy (Nginx / Caddy / Cloud Load Balancer), `NEXT_PUBLIC_API_URL` build argument.

**Requires Code Implementation Before Production Scale:**
1. **PostgreSQL Adapter (`backend/auth.py` & `mediconnect/db.py`):** Current SQL uses direct `sqlite3` (`?` placeholders, `AUTOINCREMENT`, `PRAGMA table_info`). Replace with SQLAlchemy / `psycopg` + Alembic migrations before connecting `docker-compose.yml`'s `postgres:16-alpine` container.
2. **Distributed Rate Limiter & Idempotency Store:** Move `_RATE_BUCKETS` and `_RECENT_MUTATIONS` from process memory to Redis for multi-worker Uvicorn scaling.
3. **Object Storage & Backups:** Migrate `private_uploads/` & `voice_demos/` to S3/GCS with signed URLs and automated daily DB snapshot backups.

---

<a id="part-16"></a>
## Part 16 — Future Roadmap & Improvements *(Proposals Only)*

| Horizon | Proposed Enhancement | Objective & User Benefit | Technical Dependency | Complexity | Priority |
| :--- | :--- | :--- | :--- | :---: | :---: |
| **Short-Term** | Auto-trigger Pharmacy Consent on Doctor Rx | Eliminate manual gap between `POST /doctor/prescriptions` and `/continuity/consent/request` | Hook `doctors.py` -> `continuity.py` | Low | **P0** |
| **Short-Term** | Complete PostgreSQL + Alembic Adapter | Unlock horizontal container scaling with `docker-compose.yml` | SQLAlchemy / `psycopg3`, Alembic | Medium | **P0** |
| **Short-Term** | Feedback & Moderation Module *(Workflow I)* | Capture post-visit patient ratings & Admin moderation queue | New `feedback` table + `/api/feedback` | Low | **P1** |
| **Medium-Term** | Email Magic-Link One-Click Consent | Allow patients to Approve/Deny Rx straight from inbox securely | Signed HMAC URL GET/POST confirmation route | Medium | **P1** |
| **Medium-Term** | Distributed Redis Cache & Task Queue | Multi-replica API idempotency, rate limits & async SMS/email | Redis + Celery/ARQ | Medium | **P2** |
| **Long-Term** | HL7 FHIR R4 Export & ABDM / Clinic SSO | Export prescriptions & reports in interoperable clinical standards | FHIR serializer + OAuth2/OIDC | High | **P2** |
| **Long-Term** | Real-Time Telephony & WhatsApp Reminders | Deliver bidirectional voice/WhatsApp dose confirmations | Sarvam/Twilio/Meta Business APIs | High | **P3** |

---

<a id="part-17"></a>
## Part 17 — Team Onboarding, Contribution Guide & Demo Scripts

![Figure 15 — Developer Contribution & Verification Lifecycle](HealSync_AI_Architecture_Diagrams/15_development_lifecycle_diagram.svg)

### 12-Step Beginner Learning Path
1. Read **Part 2** (Elevator pitch & USP) → 2. Review the 5 portals (**Part 3**) → 3. Trace **Workflows A–J** (**Part 4**) → 4. Inspect **Tech Stack** (**Part 5**) → 5. Study layered architecture (**Part 6**) → 6. Run locally via **Part 13** → 7. Inspect `healsync.db` tables (**Part 8**) → 8. Browse `/docs` Swagger UI & `HealSync_AI_API_Reference.md` → 9. Read `mediconnect/agents.py` + `rules.py` → 10. Make a small UI/API change on a feature branch → 11. Run `python3 -m pytest tests/ -v` + `npm run build` → 12. Review **Part 15** before deployment.

### Team Responsibility Matrix *(Editable Template — Assign Team Members Here)*

| Workstream | Scope / Folders | Core Skills Needed | Assigned Owner |
| :--- | :--- | :--- | :--- |
| **Frontend UI & React Bits** | `frontend/src/app/`, `components/` | Next.js 16, React 19, TypeScript, Tailwind CSS | *Unassigned* |
| **Backend API & RBAC** | `backend/app.py`, `auth.py`, `routers/` | Python 3.12, FastAPI, Pydantic, JWT | *Unassigned* |
| **AI Agents & Rules** | `mediconnect/agents.py`, `rules.py`, `healing.py` | Prompt design, JSON tools, deterministic guards | *Unassigned* |
| **Database & Migrations** | `mediconnect/db.py`, `backend/schema.py` | SQLite, SQL schema, Postgres migration | *Unassigned* |
| **Comms, Email & Voice** | `email_policy.py`, `notifications.py`, `inbox.py`, `voice.py` | SMTP/IMAP, MIME headers, TTS | *Unassigned* |
| **QA & Security** | `tests/`, Playwright / Postman / CI | `pytest`, RBAC negative testing | *Unassigned* |

### Presentation & Demo Scripts
- **2-Minute Demo Script:** Open `/` in Light & Dark mode → Hover `WorkflowShowcase` stages → Click `Rx Consent Gate` inside `AgentRelay` → Flip a Role card → Sign in to `/admin` to show Physical Verification & `Online/Ollama` switch → Sign in to `/patient` to show **APPROVE/DENY** Pharmacy Consent & 4-option Reminder.
- **Reviewer Q&A Prep:**
  - *Can the AI hallucinate a prescription?* **No.** `MASTER_SYSTEM_PROMPT` forbids it, sub-agents only insert `status='proposed'`, and only authenticated `doctor` users assigned via `treating_doctor_id` can call `submit_doctor_order()`.
  - *Why can't pharmacies view prescriptions automatically?* `GET /api/continuity/consent` enforces `WHERE decision = 'approved'`, preserving patient choice.
  - *What happens if an email server or Sarvam API fails?* `notifications.py` logs failures to `email_outbox` and falls back to System SMTP; `voice.py` falls back cleanly to `edge-tts`/`gTTS`.

---

<a id="part-18"></a>
## Part 18 — Glossary: Zero-to-Hero Technical Dictionary

| Term | Simple Definition | Real-World Analogy | How HealSync AI Uses It |
| :--- | :--- | :--- | :--- |
| **API / REST** | Structured URLs exchanging JSON between client & server | Waiter carrying orders between kitchen & table | FastAPI serves 84 paths under `/api/*` |
| **JWT** | Signed digital ID card verifying who logged in | Stamped wristband at a conference | `backend/auth.py` issues HS256 tokens (`24h`) |
| **RBAC** | Permissions tied to user roles | Hospital keycards (ward vs pharmacy vault) | `require_roles()` + `ensure_patient_access()` |
| **HTTP 409 Conflict** | Rejecting a duplicate colliding operation | Refusing to swipe a card twice in 3 seconds | `global_double_submit_guard` 3.5s mutation lock |
| **LLM** | Language model generating structured text/tool calls | Smart coordinator reading notes | Gemini / local Ollama via `mediconnect/llm.py` |
| **AI Agent & Tools** | LLM granted specific callable Python functions | Assistant given approved forms—not blank checks | `master_agent` + 6 sub-agents in `agents.py` |
| **Deterministic Rule** | Strict `if/else` code check with zero guesswork | Airport metal detector | `validate_proposals()`, `authorize_email_send()` |
| **SMTP / IMAP** | Protocols for sending (`587`) and reading (`993`) email | Outgoing postbox vs incoming mailbox | Role notifications (`notifications.py`) & auto-reply (`inbox.py`) |
| **TTS** | Converting written text into spoken audio | Automated clinic reminder phone voice | `voice.py` (Sarvam `bulbul:v2` + `edge-tts`/`gTTS`) |
| **RAG / Embeddings** | Searching vector chunks from external docs | Looking up an index before answering | **Not used** in HealSync AI (tools query SQLite directly) |
| **Webhooks** | External HTTP callbacks pushing events to your server | Doorbell ringing when a courier arrives | **Not currently implemented** (worker polls SQLite & IMAP) |
| **Audit Trail** | Append-only ledger recording every important action | Black-box flight recorder | `audit_log` & `email_config_audit` tables |

---

<a id="part-19"></a>
## Part 19 — Visual Diagram & Screenshot Index

All **15 vector SVG diagrams** are saved in `docs/HealSync_AI_Architecture_Diagrams/`:

1. `01_project_overview_diagram.svg` — Problem vs. Continuity Solution Loop
2. `02_healthcare_ecosystem_diagram.svg` — 5 Roles + Service Bot Boundaries
3. `03_system_architecture_diagram.svg` — Four-Tier System Architecture
4. `04_patient_journey_diagram.svg` — 8-Stage Patient Continuity Lifecycle
5. `05_role_based_workflow_diagram.svg` — Cross-Portal Swimlane Workflow
6. `06_ai_agent_orchestration_diagram.svg` — Master Agent + 6 Sub-Agents + Rules Gate
7. `07_database_er_diagram.svg` — 32 SQLite Tables Entity-Relationship Map
8. `08_api_communication_diagram.svg` — REST Guardrail + Async Worker Cycle
9. `09_rx_pharmacy_consent_sequence.svg` — Rx Consent (`APPROVE` vs `DENY`) Sequence
10. `10_reminder_adherence_sequence.svg` — Smart Reminder & Patient-Only Voice Sequence
11. `11_diagnostic_workflow_diagram.svg` — Home Collection & Private Lab Report Flow
12. `12_email_notification_flow.svg` — Role Email Governance & IMAP Routing
13. `13_auth_authorization_diagram.svg` — Authentication, Revocation & RBAC Isolation
14. `14_deployment_architecture.svg` — Local Runtime vs Docker Compose Topology
15. `15_development_lifecycle_diagram.svg` — Contribution & Verification Lifecycle

*(See **Part 4**, **Part 6**, **Part 7**, **Part 8**, **Part 10**, **Part 11**, **Part 12**, **Part 15**, and **Part 17** above for inline figures, plus Figure 04 embedded below.)*

![Figure 04 — Complete Patient Journey (8 Continuity Stages)](HealSync_AI_Architecture_Diagrams/04_patient_journey_diagram.svg)

---

<a id="part-20"></a>
## Part 20 — Summary & Verification Record

HealSync AI demonstrates how multi-agent AI coordination can safely assist healthcare continuity without compromising clinical authority, prescription privacy, or operational reliability. Every workflow, API path (`84` paths / `92` operations), database table (`32` tables), UI component, and integration status recorded in this blueprint has been verified directly against source files and live execution (`20/20` pytest passing; `11/11` Next.js static pages built).
