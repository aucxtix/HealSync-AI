# HealSync AI — API Design (`/api`)

Interactive OpenAPI / Swagger UI is served at **`http://localhost:8000/docs`**.

## Health & Integrations
- `GET /api/health` — Backend health, DB status, and truthful external integration status (`configured` vs `demo`).

## Authentication & Accounts (`/api/auth`)
- `POST /api/auth/register` — Register a new patient account (creates `users` + `patients` record).
- `POST /api/auth/login` — Authenticate with email/password, returns JWT access token + user profile.
- `POST /api/auth/logout` — Revoke current session token.
- `GET /api/auth/me` — Current authenticated user profile.
- `PATCH /api/auth/me` — Update personal profile, location, language, emergency contact, notification preferences.
- `POST /api/auth/forgot-password` — Generate a password reset token (emailed via `notifications.send_email`).
- `POST /api/auth/reset-password` — Reset password using a valid reset token.
- `POST /api/auth/request-deletion` — Request patient account deletion (audit-logged).

## Patient Portal (`/api/patients`, `/api/appointments`, `/api/adherence`, `/api/recovery`)
- `GET /api/patients/me/dashboard` — Live summary (doctor, next appointment, orders, adherence %, reminders, reports, pending actions).
- `GET /api/patients/me/history` — Chronological patient activity history.
- `PUT /api/patients/me/medical-profile` — Update medical history, allergies, and symptoms.
- `GET /api/doctors/match` — Smart doctor ranking reusing `find_doctors` logic (`specialty`, `location`, `language`, `urgency`).
- `GET /api/doctors/{doctor_id}/slots` — Free teleconsultation & OPD slots.
- `POST /api/appointments/book` — Propose & validate booking (reuses `validate_proposals`).
- `POST /api/appointments/{task_id}/approve` — Confirm booking (reuses `approve_task`, creates Meet link / OPD info & reminder).
- `POST /api/appointments/{task_id}/decline` — Decline proposal (reuses `decline_task`).
- `GET /api/reports` / `POST /api/reports/upload` — Upload PDF/JPG/PNG securely & list authorized reports.
- `GET /api/reports/{lab_id}/download` — Authorized private file download.
- `POST /api/adherence/respond` — Record `YES` / `NO` / `IGNORE` (reuses `record_adherence_response` + voice escalation).
- `GET /api/adherence/logs` — Adherence history & percentage.
- `POST /api/recovery/checkins` — Submit structured recovery check-in (reuses `submit_recovery_checkin`).
- `GET /api/recovery/checkins` — List check-ins.
- `POST /api/voice/generate` — Generate Sarvam AI / neural TTS voice file (reuses `run_sarvam_voice_demo`).
- `GET /api/voice/{patient_id}/audio` — Authorized audio playback stream.

## Doctor Portal (`/api/doctor`)
- `GET /api/doctor/dashboard` — Today's appointments, pending reports, adherence alerts, stats.
- `GET /api/doctor/patients` — Assigned patients (search/filter).
- `GET /api/doctor/patients/{patient_id}` — Authorized patient history, allergies, reports, prescriptions, check-ins, adherence.
- `POST /api/doctor/slots` / `DELETE /api/doctor/slots/{slot_id}` — Manage OPD & teleconsultation availability.
- `POST /api/doctor/notes` — Add clinical consultation notes.
- `POST /api/doctor/prescriptions` — Issue digital prescription (reuses `submit_doctor_order`).
- `POST /api/doctor/prescriptions/{task_id}/amend` — Controlled amendment (preserves original immutable version).
- `POST /api/doctor/test-orders` — Issue lab test order (reuses `submit_doctor_order`).
- `POST /api/doctor/reports/{lab_id}/review` — Mark lab report reviewed.

## Pharmacy Portal (`/api/pharmacy`)
- `GET /api/pharmacy/dashboard` — Order queue, low-stock alerts, fulfilment counts.
- `GET /api/pharmacy/stock` / `POST /api/pharmacy/stock` / `PATCH /api/pharmacy/stock/{id}` / `DELETE /api/pharmacy/stock/{id}` — Full medicine inventory CRUD.
- `GET /api/pharmacy/orders` — Prescription order queue (search/filter).
- `PATCH /api/pharmacy/orders/{task_id}/status` — Advance delivery status (reuses `update_delivery_status`).

## Lab Technician Portal (`/api/lab`)
- `GET /api/lab/dashboard` — Assigned collections, availability, completed count.
- `PATCH /api/lab/availability` — Update area & availability.
- `GET /api/lab/collections` — Assigned sample collections only.
- `PATCH /api/lab/collections/{task_id}/status` — Update collection stage (`accepted`, `sample_collected`, `processing`, `completed`).
- `POST /api/lab/reports/{lab_id}/verify` — Verify & submit report (authorized roles only).

## AI Orchestrator (`/api/ai`)
- `POST /api/ai/chat` — Emergency gate -> `Master Agent` -> `validate_proposals()` (live existing engine).
- `GET /api/ai/tasks` — Pending/recent AI proposals & executions.

## Emergency & Ambulance (`/api/emergency`)
- `POST /api/emergency/request` — Log emergency & create ambulance request (`requested -> awaiting_dispatch -> confirmed -> en_route -> arrived -> completed`).
- `GET /api/emergency/requests` — Role-scoped emergency requests.
- `PATCH /api/emergency/requests/{request_id}/status` — Authorized status update (honest manual dispatch when no live provider).

## Sponsorship (`/api/sponsorship`)
- `POST /api/sponsorship/contribute` — Record simulated/confirmed contribution (reuses `sponsor_delivery`).
- `GET /api/sponsorship/metrics` — Impact KPIs (reuses `get_impact_metrics`).

## Admin Control Centre (`/api/admin`)
- `GET /api/admin/overview` — Platform-wide real database metrics.
- `GET /api/admin/users` / `POST /api/admin/users` / `PATCH /api/admin/users/{id}` / `DELETE /api/admin/users/{id}` — Account CRUD, suspension/reactivation (protects last active super-admin).
- `GET /api/admin/audit` — Searchable/filterable global append-only audit log + CSV export.
- `GET /api/admin/tasks` / `POST /api/admin/tasks/{task_id}/retry` — AI agent & failed workflow monitoring + controlled retry.
- `POST /api/admin/heal` — Trigger `run_healing_cycle`.
- `POST /api/admin/reminders/send-due` — Trigger `send_due_reminders`.
- `GET /api/admin/notifications` — View `email_outbox`.
