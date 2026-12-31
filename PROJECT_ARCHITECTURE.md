# HealSync AI — Project Architecture

## Overview
**HealSync AI** is an end-to-end healthcare continuity-of-care platform built on top of the existing Python multi-agent engine (`mediconnect/`). It preserves the safety-first proposal-only AI architecture and extends it with a **FastAPI** REST backend, role-based authentication & RBAC, and a **Next.js + React + TypeScript + Tailwind CSS** multi-portal frontend.

## Layered Architecture

```
Next.js Frontend (frontend/)
  ├── Public Landing & Auth (/ , /login , /register)
  ├── Patient Portal (/patient)
  ├── Doctor Portal (/doctor)
  ├── Pharmacy Portal (/pharmacy)
  ├── Lab Technician Portal (/lab)
  └── Admin Command Centre (/admin)
          │  REST / JSON + Bearer JWT
          ▼
FastAPI Backend (backend/)
  ├── app.py (CORS, exception handling, OpenAPI /docs, /api/health)
  ├── auth.py (bcrypt password hashing, JWT tokens, RBAC & object-level checks)
  ├── schema.py (Additive migrations for users, sessions, reports, ambulance, notes, settings)
  ├── routers/ (auth, patients, doctors, pharmacy, labs, appointments, prescriptions,
  │             adherence, recovery, emergency, admin, ai, sponsorship, audit, notifications)
  └── worker.py (Managed background runner for reminders, inbox-reply, healing)
          │  Direct reuse of existing Python modules
          ▼
Existing Core Engine (mediconnect/) — PRESERVED
  ├── db.py (12 original SQLite tables + audit_log helper)
  ├── rules.py (Emergency regex gate, proposal validation, doctor-order auth, approvals, delivery)
  ├── llm.py (OpenAI-compatible client with 429/503 retry + ToolAgent)
  ├── agents.py (Master Agent + 6 specialized sub-agents)
  ├── notifications.py (Role-based SMTP + email_outbox + attachments + due reminders)
  ├── inbox.py (IMAP polling + order-query routing + auto-reply)
  ├── adherence.py (YES/NO/IGNORE tracking + voice escalation + recovery check-ins)
  ├── voice.py (Sarvam AI TTS with edge-tts/gTTS neural speech fallback)
  └── healing.py (Failure detection + guarded fix agent + escalation)
          │
          ▼
Persistence Layer
  ├── Local Dev: SQLite (`healsync.db`)
  └── Production: PostgreSQL (`DATABASE_URL` via adapter / Docker Compose)
```

## Safety Architecture
1. **Deterministic Emergency Gate First:** `check_emergency()` executes before any LLM call. Red-flag symptoms bypass AI, log `emergency_detected`, trigger an ambulance request record, and alert the emergency contact.
2. **Proposal-Only AI Agents:** Sub-agents only write `status='proposed'` tasks. They never diagnose, prescribe, or confirm bookings/orders.
3. **Server-Side RBAC & Object Ownership:** Every protected endpoint verifies JWT identity, role, resource ownership, and treating-doctor/assigned-technician relationship.
4. **Controlled Prescriptions & Reports:** Only a patient's treating doctor may issue prescriptions or test orders. Uploaded reports are stored privately outside the public web root and served only through authorized API endpoints.
5. **Honest Integration States:** External providers (Sarvam AI live telephony, Google Calendar/Meet, SMS/WhatsApp, Payments, Ambulance dispatch) report truthful `configured` vs `sandbox`/`demo` status via `/api/health` and `/api/admin/integrations`.
