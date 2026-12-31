# HealSync AI V2 — Technical Audit & Transformation Roadmap

## Current Verified Baseline
- **Backend:** FastAPI (`backend/app.py`) wrapping preserved `mediconnect/` multi-agent engine (Master Agent + 6 sub-agents).
- **Database:** SQLite (`healsync.db`) with 12 core tables + 10 additive auth/clinical/governance tables.
- **Email Governance:** Centralized `authorize_email_send()` in `mediconnect/email_policy.py`, smart single-destination routing in `mediconnect/email_router.py`, 10 approved templates, live SMTP verified across all 5 roles.
- **Frontend:** Next.js 16 + React + TypeScript + Tailwind CSS with 9 prerendered routes and `DavidHDev/react-bits` skill installed.
- **Tests:** `14/14` passing (`tests/test_mediconnect.py`, `tests/test_api.py`, `tests/test_email_policy.py`).

## V2 Enhancements Implemented in This Pass
1. **Clinical Evergreen Theme (Light + Dark):** Full CSS variable token system (`#123B35`, `#1D5147`, `#4C8A7B`, `#F7F6F0` / `#151C1A`) with system preference detection and persistent toggle across every portal.
2. **ActionButton Lifecycle Component:** Real `IDLE -> LOADING -> SUCCESS / ERROR` button state driven strictly by backend promises (never fakes success).
3. **HealSync Pulse:** Universal role-scoped priority alert engine (`CRITICAL`, `HIGH`, `MEDIUM`, `INFORMATIONAL`) with persistent acknowledgement table (`pulse_acknowledgements`).
4. **Continuity Passport:** Unified chronological patient care timeline aggregating appointments, prescriptions, orders, reports, adherence, recovery check-ins, and emergency events with RBAC & filtering.
5. **Care Gap Detection:** Deterministic monitor detecting unfulfilled prescriptions, delivered orders lacking adherence logs, unverified lab reports, and worsening recovery trends.
6. **Professional Email Display Names:** `From:` formatted as `Doctor | HealSync AI`, `Pharmacy | HealSync AI`, `Medical Team | HealSync AI`, `System Support | HealSync AI`, keeping independent notifications unthreaded.
