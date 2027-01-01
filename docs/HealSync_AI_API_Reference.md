# HealSync AI — Complete Developer API Reference

> **Source of Truth:** Extracted directly from the running FastAPI OpenAPI schema (`/openapi.json`, **84 unique paths / 92 HTTP operations**) and `backend/routers/*.py` dependency annotations.
> **Local Base URL:** `http://127.0.0.1:8000` • **Swagger UI:** `/docs` • **ReDoc:** `/redoc`

## Authentication, Bot Scope & Request Guardrails

1. **Bearer JWT / Cookie (`backend/auth.py`):** Sign in via `POST /api/auth/login` or `POST /api/auth/register`. Supply `Authorization: Bearer <token>` (HS256, 24h expiry, checked against `revoked_tokens` by `jti`).
2. **Internal Service Bot:** Supply `X-Bot-Key: <BOT_API_KEY>` to authenticate as the restricted `bot` role for `POST /api/ai/chat` or internal worker orchestration.
3. **Global Double-Submit Idempotency Guard (`backend/app.py`):** All mutating calls (`POST`, `PUT`, `PATCH`, `DELETE`) excluding `/api/auth/*` and `/api/health` are fingerprinted by `SHA-256(Authorization + Method + Path + Body)`. Concurrent in-flight duplicates or identical repeats within **3.5 seconds** receive **`HTTP 409 Conflict`**.
4. **Standard Error Envelope:** JSON `{ "detail": "..." }` across `400`, `401`, `403`, `404`, `409`, `410`, `413`, `422`, `429` (rate limit: 30 req/60s on auth routes), and `500`.

## AI, Adherence, Recovery, Emergency & Impact (14 operations)

| Method | Endpoint | Purpose | Allowed Roles | Parameters | Request Body (`*` = required) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/adherence/logs` | Adherence Logs | patient | — | — |
| `POST` | `/api/adherence/respond` | Adherence Respond | patient | — | **AdherenceRequest**: `medicine`*, `response`*, `reason` |
| `POST` | `/api/ai/chat` | Ai Chat | patient, doctor, admin, bot | — | **AIChatRequest**: `message`*, `session_id` |
| `POST` | `/api/demo/run` | Run Role Demo | patient, doctor, pharmacist, lab_tech, admin | — | application/json |
| `GET` | `/api/demo/scenarios` | List Demo Scenarios | patient, doctor, pharmacist, lab_tech, admin | — | — |
| `POST` | `/api/emergency/request` | Create Emergency Request | patient, doctor, admin | — | **EmergencyRequest**: `symptoms`*, `location`*, `severity`, `hospital_destination`, `notes` |
| `GET` | `/api/emergency/requests` | List Emergency Requests | patient, doctor, admin | — | — |
| `PATCH` | `/api/emergency/requests/{request_id}/status` | Update Ambulance Status | admin, doctor | `request_id` (path) | **AmbulanceStatusRequest**: `status`*, `notes` |
| `GET` | `/api/recovery/checkins` | List Checkins | patient | — | — |
| `POST` | `/api/recovery/checkins` | Create Checkin | patient | — | **CheckinRequest**: `text`*, `use_llm` |
| `POST` | `/api/sponsorship/contribute` | Contribute Sponsorship | patient, doctor, admin | — | **SponsorRequest**: `amount`*, `beneficiary_patient_id` |
| `GET` | `/api/sponsorship/metrics` | Sponsorship Metrics | Any authenticated role | — | — |
| `POST` | `/api/voice/generate` | Generate Voice | patient, doctor, admin | — | **VoiceRequest**: `medicine`, `patient_id` |
| `GET` | `/api/voice/{patient_id}/audio` | Get Voice Audio | Any authenticated role | `patient_id` (path) | — |

## Admin Control Centre (15 operations)

| Method | Endpoint | Purpose | Allowed Roles | Parameters | Request Body (`*` = required) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/admin/audit` | List Audit | admin | `actor` (query), `action` (query), `search` (query), `limit` (query) | — |
| `GET` | `/api/admin/audit/export` | Export Audit Csv | admin | — | — |
| `POST` | `/api/admin/heal` | Trigger Heal | admin | — | — |
| `GET` | `/api/admin/llm-mode` | Get Llm Mode | admin | — | — |
| `POST` | `/api/admin/llm-mode` | Set Llm Mode | admin | — | **LLMModeRequest**: `mode`*, `model` |
| `GET` | `/api/admin/notifications` | List Notifications | admin | — | — |
| `GET` | `/api/admin/overview` | Admin Overview | admin | — | — |
| `POST` | `/api/admin/reminders/send-due` | Trigger Reminders | admin | — | — |
| `POST` | `/api/admin/run-agent` | Run Agent Workflow Check | admin | — | — |
| `GET` | `/api/admin/tasks` | List Tasks | admin | `status` (query) | — |
| `POST` | `/api/admin/tasks/{task_id}/retry` | Retry Task | admin | `task_id` (path) | — |
| `GET` | `/api/admin/users` | List Users | admin | `role` (query), `search` (query), `limit` (query), `offset` (query) | — |
| `POST` | `/api/admin/users` | Create User | admin | — | **AdminUserCreateRequest**: `name`*, `email`*, `role`*, `password`*, `linked_entity_id`, `phone` |
| `DELETE` | `/api/admin/users/{target_user_id}` | Delete User | admin | `target_user_id` (path) | — |
| `PATCH` | `/api/admin/users/{target_user_id}` | Update User | admin | `target_user_id` (path) | **AdminUserUpdateRequest**: `name`, `role`, `status`, `phone`, `linked_entity_id` |

## Email Governance (8 operations)

| Method | Endpoint | Purpose | Allowed Roles | Parameters | Request Body (`*` = required) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/admin/email-governance/history` | Governance History | admin | — | — |
| `GET` | `/api/admin/email-governance/mailboxes` | List Mailboxes | admin | — | — |
| `PATCH` | `/api/admin/email-governance/mailboxes/{mailbox_id}` | Update Mailbox | admin | `mailbox_id` (path) | **MailboxUpdateRequest**: `display_name`, `active`, `can_send`, `can_receive`, `self_email_policy` |
| `GET` | `/api/admin/email-governance/matrix` | Get Matrix | admin | — | — |
| `PUT` | `/api/admin/email-governance/matrix` | Update Matrix Rule | admin | — | **MatrixUpdateRequest**: `sender_role`*, `recipient_role`*, `allowed`*, `constraint_note` |
| `GET` | `/api/admin/email-governance/templates` | List Templates | admin | — | — |
| `PUT` | `/api/admin/email-governance/templates/{template_key}` | Update Template | admin | `template_key` (path) | **TemplateUpdateRequest**: `subject_template`*, `body_template`* |
| `POST` | `/api/admin/email-governance/test-authorize` | Test Authorization And Routing | admin | — | **TestPolicyRequest**: `sender_role`*, `recipient`*, `subject`, `body`, `emergency_reason` |

## Patients & Appointments (11 operations)

| Method | Endpoint | Purpose | Allowed Roles | Parameters | Request Body (`*` = required) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/appointments/book` | Book Appointment | patient | — | **BookAppointmentRequest**: `slot_id`*, `summary` |
| `POST` | `/api/appointments/{task_id}/approve` | Approve Appointment Or Order | patient, admin | `task_id` (path) | — |
| `POST` | `/api/appointments/{task_id}/decline` | Decline Appointment Or Order | patient, admin | `task_id` (path) | — |
| `GET` | `/api/doctors/match` | Match Doctors | Any authenticated role | `specialty` (query), `location` (query), `language` (query), `urgency` (query) | — |
| `GET` | `/api/doctors/{doctor_id}/slots` | Get Doctor Slots | Any authenticated role | `doctor_id` (path), `visit_type` (query) | — |
| `GET` | `/api/patients/me/dashboard` | Patient Dashboard | patient | — | — |
| `GET` | `/api/patients/me/history` | Patient History | patient | — | — |
| `PUT` | `/api/patients/me/medical-profile` | Update Medical Profile | patient | — | **MedicalProfileRequest**: `medical_history`, `allergies`, `current_symptoms`, `blood_group` |
| `GET` | `/api/reports` | List Reports | Any authenticated role | `patient_id` (query) | — |
| `POST` | `/api/reports/upload` | Upload Report | patient, doctor, lab_tech, admin | — | **Body_upload_report_api_reports_upload_post**: `test_name`*, `summary`, `patient_id`, `lab_id`, `file`* |
| `GET` | `/api/reports/{lab_id}/download` | Download Report | Any authenticated role | `lab_id` (path) | — |

## Authentication (8 operations)

| Method | Endpoint | Purpose | Allowed Roles | Parameters | Request Body (`*` = required) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/forgot-password` | Forgot Password | Public | — | **ForgotPasswordRequest**: `email`* |
| `POST` | `/api/auth/login` | Login | Public | — | **LoginRequest**: `email`*, `password`* |
| `POST` | `/api/auth/logout` | Logout | Any authenticated role | — | — |
| `GET` | `/api/auth/me` | Me | Any authenticated role | — | — |
| `PATCH` | `/api/auth/me` | Update Me | Any authenticated role | — | **ProfileUpdateRequest**: `name`, `phone`, `location`, `language`, `emergency_contact_name`, `emergency_contact_email`, `notification_prefs` |
| `POST` | `/api/auth/register` | Register | Public | — | **RegisterRequest**: `name`*, `email`*, `password`*, `location`, `language`, `phone`, `emergency_contact_name`, `emergency_contact_email` |
| `POST` | `/api/auth/request-deletion` | Request Deletion | Any authenticated role | — | **DeletionRequest**: `reason` |
| `POST` | `/api/auth/reset-password` | Reset Password | Public | — | **ResetPasswordRequest**: `token`*, `new_password`* |

## Onboarding, Pharmacy Consent & Smart Reminders (9 operations)

| Method | Endpoint | Purpose | Allowed Roles | Parameters | Request Body (`*` = required) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/continuity/consent` | List Consents | patient, doctor, pharmacist, admin | — | — |
| `POST` | `/api/continuity/consent/request` | Create Consent Request | doctor, admin | — | **ConsentCreateRequest**: `rx_id`*, `patient_id`*, `doctor_id`, `medicines_summary`*, `expires_hours` |
| `POST` | `/api/continuity/consent/{rx_id}/order-status` | Update Order Status | pharmacist, admin | `rx_id` (path) | **OrderStatusRequest**: `order_status`* |
| `POST` | `/api/continuity/consent/{rx_id}/respond` | Respond Consent | patient, admin | `rx_id` (path) | **ConsentRespondRequest**: `decision`*, `token` |
| `GET` | `/api/continuity/reminders/history` | Reminder History | patient, doctor, admin | — | — |
| `POST` | `/api/continuity/reminders/respond` | Respond Reminder | patient | — | **ReminderRespondRequest**: `reminder_id`, `medicine`*, `response`*, `note` |
| `GET` | `/api/continuity/verifications` | List Verifications | admin | `entity_type` (query) | — |
| `POST` | `/api/continuity/verifications/approve` | Approve Verification | admin | — | **VerificationActionRequest**: `entity_type`*, `entity_id`*, `display_name`, `credentials_ref`, `interview_date`, `interview_notes` |
| `POST` | `/api/continuity/verifications/deactivate` | Deactivate Verification | admin | — | **VerificationActionRequest**: `entity_type`*, `entity_id`*, `display_name`, `credentials_ref`, `interview_date`, `interview_notes` |

## Doctor Portal (10 operations)

| Method | Endpoint | Purpose | Allowed Roles | Parameters | Request Body (`*` = required) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/doctor/dashboard` | Doctor Dashboard | doctor | — | — |
| `POST` | `/api/doctor/notes` | Add Clinical Note | doctor | — | **ClinicalNoteRequest**: `patient_id`*, `note_text`*, `appointment_task_id` |
| `GET` | `/api/doctor/patients` | List Assigned Patients | doctor | `search` (query) | — |
| `GET` | `/api/doctor/patients/{patient_id}` | Get Patient Detail | doctor, admin | `patient_id` (path) | — |
| `POST` | `/api/doctor/prescriptions` | Issue Prescription | doctor | — | **PrescriptionCreateRequest**: `patient_id`*, `item`*, `strength`, `dosage`, `frequency`, `duration`, `quantity`, `notes`, `warnings`, `follow_up_date` |
| `POST` | `/api/doctor/prescriptions/{task_id}/amend` | Amend Prescription | doctor | `task_id` (path) | **PrescriptionAmendRequest**: `item`*, `strength`, `dosage`, `frequency`, `duration`, `quantity`, `notes`, `change_reason`* |
| `POST` | `/api/doctor/reports/{lab_id}/review` | Mark Report Reviewed | doctor | `lab_id` (path) | — |
| `POST` | `/api/doctor/slots` | Create Slot | doctor | — | **SlotCreateRequest**: `slot_time`*, `visit_type` |
| `DELETE` | `/api/doctor/slots/{slot_id}` | Delete Slot | doctor | `slot_id` (path) | — |
| `POST` | `/api/doctor/test-orders` | Issue Test Order | doctor | — | **TestOrderCreateRequest**: `patient_id`*, `test_name`*, `notes`, `request_home_collection` |

## Health (1 operations)

| Method | Endpoint | Purpose | Allowed Roles | Parameters | Request Body (`*` = required) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | Health Check | Public | — | — |

## Lab Technician Portal (5 operations)

| Method | Endpoint | Purpose | Allowed Roles | Parameters | Request Body (`*` = required) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `PATCH` | `/api/lab/availability` | Update Availability | lab_tech | — | **AvailabilityRequest**: `area`*, `available`* |
| `GET` | `/api/lab/collections` | List Collections | lab_tech, admin | — | — |
| `PATCH` | `/api/lab/collections/{task_id}/status` | Update Collection Status | lab_tech, admin | `task_id` (path) | **CollectionStatusRequest**: `status`*, `scheduled_time` |
| `GET` | `/api/lab/dashboard` | Lab Dashboard | lab_tech, admin | — | — |
| `POST` | `/api/lab/reports/{lab_id}/verify` | Verify Report | lab_tech, doctor, admin | `lab_id` (path) | — |

## Pharmacy Portal (7 operations)

| Method | Endpoint | Purpose | Allowed Roles | Parameters | Request Body (`*` = required) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/pharmacy/dashboard` | Pharmacy Dashboard | pharmacist, admin | — | — |
| `GET` | `/api/pharmacy/orders` | List Orders | pharmacist, admin | `status` (query) | — |
| `PATCH` | `/api/pharmacy/orders/{task_id}/status` | Set Order Status | pharmacist, admin | `task_id` (path) | **DeliveryStatusRequest**: `status`* |
| `GET` | `/api/pharmacy/stock` | List Stock | Any authenticated role | `search` (query) | — |
| `POST` | `/api/pharmacy/stock` | Create Stock | pharmacist, admin | — | **StockCreateRequest**: `pharmacy_id`, `pharmacy_name`, `medicine`*, `quantity`* |
| `DELETE` | `/api/pharmacy/stock/{stock_id}` | Delete Stock | pharmacist, admin | `stock_id` (path) | — |
| `PATCH` | `/api/pharmacy/stock/{stock_id}` | Update Stock | pharmacist, admin | `stock_id` (path) | **StockUpdateRequest**: `medicine`, `quantity` |

## HealSync Pulse & Continuity Passport (4 operations)

| Method | Endpoint | Purpose | Allowed Roles | Parameters | Request Body (`*` = required) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/pulse/alerts` | Get Pulse Alerts | Any authenticated role | — | — |
| `POST` | `/api/pulse/alerts/{alert_id}/acknowledge` | Acknowledge Alert | Any authenticated role | `alert_id` (path) | — |
| `GET` | `/api/pulse/care-gaps` | Get Care Gaps | Any authenticated role | `patient_id` (query) | — |
| `GET` | `/api/pulse/passport/{patient_id}` | Get Continuity Passport | Any authenticated role | `patient_id` (path), `event_type` (query) | — |
