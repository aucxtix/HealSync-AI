# HealSync AI — End-to-End Continuity of Care Platform

A full-stack, role-based healthcare continuity platform wrapping the existing local Python multi-agent engine (`mediconnect/`) with **FastAPI**, **SQLite / PostgreSQL**, server-side **RBAC**, **Next.js + React + TypeScript + Tailwind CSS**, and **React Bits** design craftsmanship.

## Architecture
- **Frontend (`frontend/`):** Editorial landing page, auth (`/login`, `/register`), and 5 dedicated portals (`/patient`, `/doctor`, `/pharmacy`, `/lab`, `/admin`).
- **Backend (`backend/`):** FastAPI REST API with OpenAPI docs at `http://localhost:8000/docs`, bcrypt + JWT auth, object-level RBAC, additive DB migrations, secure report uploads, and managed background worker (`backend/worker.py`).
- **Core AI Engine (`mediconnect/` — preserved):** Master Agent + 6 specialized proposal-only sub-agents, deterministic emergency gate, role-based SMTP/IMAP emails, Sarvam AI / neural TTS voice reminders, and self-healing recovery.

## Documentation
- [PROJECT_ARCHITECTURE.md](PROJECT_ARCHITECTURE.md)
- [API_DESIGN.md](API_DESIGN.md)
- [ROLE_PERMISSION_MATRIX.md](ROLE_PERMISSION_MATRIX.md)
- [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md)
- [DEPLOYMENT.md](DEPLOYMENT.md)
- [Two-way email setup, safety and live tests](docs/TWO_WAY_EMAIL.md)
- [WORKFLOW.md](WORKFLOW.md) & [workflow.html](workflow.html)

## Quick Start (Local)
```bash
# 1. Start FastAPI backend
pip install -r requirements.txt
uvicorn backend.app:app --reload --port 8000

# 2. Start background worker (single instance)
python3 -m backend.worker --interval 60 --enable-inbox --enable-heal

# 3. Start Next.js frontend
cd frontend && npm run dev
```

## Demo Accounts (Local Testing Only)
| Role | Email | Password |
| --- | --- | --- |
| Patient (`P001`) | `patient@healsync.demo` | `Patient@123` |
| Doctor (`D001`) | `doctor@healsync.demo` | `Doctor@123` |
| Pharmacist (`PH001`) | `pharmacy@healsync.demo` | `Pharma@123` |
| Lab Tech (`TECH01`) | `lab@healsync.demo` | `LabTech@123` |
| Admin (`ADMIN01`) | `admin@healsync.demo` | `Admin@123` |

## Tests & Build
```bash
python3 -m pytest tests/ -v
cd frontend && npm run build
```
