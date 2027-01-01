# HealSync AI — Local & Production Deployment Guide

## Prerequisites
- **Local Development:** Python 3.12+, Node.js 20+, `npm`, `ffmpeg` (optional for `.wav` conversion).
- **Production:** Docker & Docker Compose.

## Local Development Startup

### 1. Environment Setup
```bash
cp .env.example .env
# Fill in SMTP_PASS, LOCAL_LLM_API_KEY (or use Ollama), and optional SARVAM_API_KEY
```

### 2. Backend API (FastAPI)
```bash
pip install -r requirements.txt
uvicorn backend.app:app --reload --port 8000
```
- OpenAPI / Swagger docs: `http://localhost:8000/docs`
- Health & integration status: `http://localhost:8000/api/health`

### 3. Background Worker (Single Instance)
Run one worker process to avoid duplicate reminders:
```bash
python3 -m backend.worker --interval 60 --enable-inbox --enable-heal
```

### 4. Frontend (Next.js)
```bash
cd frontend
npm install
npm run dev
```
- Open: `http://localhost:3000`

### 5. Demo Accounts (Local Testing Only)
| Role | Email | Password |
| --- | --- | --- |
| Patient (`P001`) | `patient@healsync.demo` | `Patient@123` |
| Doctor (`D001`) | `doctor@healsync.demo` | `Doctor@123` |
| Pharmacist (`PH001`) | `pharmacy@healsync.demo` | `Pharma@123` |
| Lab Technician (`TECH01`) | `lab@healsync.demo` | `LabTech@123` |
| Admin (`ADMIN01`) | `admin@healsync.demo` | `Admin@123` |

## Production Deployment (Docker Compose)
```bash
docker compose up --build -d
docker compose logs -f backend worker frontend
```

## Running Tests
```bash
python3 -m pytest tests/ -v
cd frontend && npm run build
```

## Two-way email

Follow [the email operations guide](docs/TWO_WAY_EMAIL.md) for the additive migration, dedicated SMTP/IMAP mailbox, receiver authentication trust, worker supervision, review queues and isolated live Gmail test. SMTP configuration alone does not enable reception.
