# HealSync AI — Visual Workflow Diagrams

## 1. End-to-End Patient Journey & Multi-Agent Orchestration

```mermaid
flowchart TD
    A["Patient Chat Input"] --> B{"Emergency Symptoms?\n(Regex Triage Gate)"}
    B -- "Yes (Red Flag)" --> C["Log emergency_detected\nNotify Emergency Contact\nRoute Ambulance Support"]
    C --> D["Reply: Call 112\n(AI Skipped)"]

    B -- "No" --> E["Master Agent\n(HealSync AI + 10-turn Memory)"]
    E --> F1["doctor_agent\nfind_doctors (location/lang/workload)\nfind_doctor_slots (teleconsult / OPD)\npropose_booking"]
    E --> F2["pharmacy_agent\ncheck_stock\nlist_doctor_prescriptions\npropose_pharmacy_order"]
    E --> F3["diagnostic_agent\nfind_nearest_technician\nlist_doctor_test_orders\npropose_sample_collection"]
    E --> F4["report_agent\nlist_reports\npropose_report_share"]
    E --> F5["followup_agent\nschedule_reminder\n(appointment / medicine / opd)"]
    E --> F6["adherence_agent\nrecord_medicine_adherence\nsubmit_recovery_update"]

    F1 & F2 & F3 & F4 --> G["SQLite tasks (status = proposed)"]
    G --> H{"Deterministic Rules Engine\n(validate_proposals)"}
    H -- "Invalid / Duplicate" --> I["Mark rejected\nLog audit_log"]
    H -- "Valid" --> J["Mark awaiting_approval"]
    J --> K{"Patient Approval\n(approvals --approve)"}
    K -- "Booking Approved" --> L["Book Slot\nGenerate Meet Link or OPD Info\nSchedule Appointment / OPD Email Reminder"]
    K -- "Pharmacy Approved" --> M["Decrement Stock\nDelivery: Order Confirmed -> Delivered\nAuto-Schedule Medicine Email Reminder"]
```

## 2. Email Reminders, Medication Adherence & Recovery Loop

```mermaid
flowchart LR
    R1["Scheduled Reminders\n(appointment / medicine / opd)"] --> R2["send_due_reminders()"]
    R2 --> R3["SMTP Email + email_outbox"]
    R3 --> R4{"Patient Dose Response"}
    R4 -- "YES" --> R5["Log Dose Taken\nUpdate Adherence %"]
    R4 -- "NO / IGNORE (1st)" --> R6["Log Reason"]
    R4 -- "Repeated NO / IGNORE" --> R7["Sarvam AI Voice Call\n+ Email Doctor"]

    C1["Recovery Check-in\n(Free Text / Voice)"] --> C2["Structure Update\n(Improving / Same / Worse)"]
    C2 -- "Mild / Moderate" --> C3["Continue Monitoring"]
    C2 -- "Severe / Red Flag" --> C4["Ambulance Support\n+ Email Emergency Contact"]
```

## 3. Doctor Order Intake & Self-Healing Recovery Loop

```mermaid
flowchart TD
    D1["Doctor Order Form\n(doctor-order)"] --> D2{"Is Treating Doctor?"}
    D2 -- "No" --> D3["Log doctor_order_rejected"]
    D2 -- "Yes" --> D4["Create Active Prescription / Test Order"]

    H1["Self-Healing Cycle\n(heal)"] --> H2["Pick One Failed / Overdue Task\n(out_of_stock, lab_cancelled,\ndelayed_report, unopened_report,\nmissed_followup)"]
    H2 --> H3["Choose Fix Agent (LLM)"]
    H3 --> H4["guard_decision()\n(Fallback to alert_admin if invalid)"]
    H4 --> H5{"Approved?"}
    H5 -- "Yes" --> H6["Update Stock / Mark Done\nLog audit_log"]
    H5 -- "No / Timeout" --> H7{"Attempts >= 2 or alert_admin?"}
    H7 -- "No" --> H8["Retry Later (failed)"]
    H7 -- "Yes" --> H9["Escalate & Alert Admin"]
```
