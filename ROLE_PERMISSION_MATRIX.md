# HealSync AI — Role & Permission Matrix

All permissions are enforced **server-side** via FastAPI dependencies (`require_roles`, object ownership checks, and treating-doctor/assigned-technician verification).

| Resource / Action | Patient | Doctor | Pharmacist | Lab Tech | Admin | Bot (Service) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Register / Login / Own Profile | Own | Own | Own | Own | Own | Service Key |
| Smart Doctor Matching & View Slots | Read | Read | — | — | Read | Read |
| Manage Doctor Slots | — | Own | — | — | All | — |
| Propose / Approve Own Booking | Own | — | — | — | View | Propose |
| View Patient Medical History / Allergies | Own | Assigned | — | Assigned (contact only) | Metadata | Task Scope |
| Issue / Amend Prescription | — | Treating Dr | — | — | View | Never |
| Issue Lab Test Order | — | Treating Dr | — | — | View | Never |
| Manage Pharmacy Inventory (CRUD) | Read Stock | Read Stock | Own Pharmacy | — | All | Read Stock |
| Update Pharmacy Delivery Status | Read Own | Read Assigned | Fulfil | — | All | — |
| Assigned Sample Collections | Read Own | Read Assigned | — | Assigned | All | Propose |
| Upload Lab Report | Own | Assigned | — | Assigned | All | — |
| Verify Lab Report | — | Assigned | — | Authorized | All | Never |
| Adherence `YES/NO/IGNORE` & Recovery Check-in | Own | Read Assigned | — | — | All | Trigger Reminder |
| Emergency & Ambulance Request | Own | Read Assigned | — | — | Manage | Route Gate |
| Sponsor a Delivery | Own | Own | — | — | View All | — |
| Account CRUD / Suspend / Role Change | — | — | — | — | All (protects last admin) | Never |
| Global Audit Log & Admin Overview | Own History | Own History | Own History | Own History | Global + Export | Log Events |
| Trigger Healing / Due Reminders | — | — | — | — | All | Restricted Scope |

## Security Guarantees
- Patients can never access another patient's records, reports, or audio files.
- Doctors can only access patients assigned to them (`treating_doctor_id == doctor_id`) and cannot amend another doctor's prescriptions.
- Pharmacists can never issue or modify prescriptions.
- Lab technicians can only view assigned collection requests.
- The last active `admin` account cannot be suspended or deleted.
- The internal `bot` identity uses a dedicated `BOT_API_KEY` header scope and cannot gain admin privileges.
