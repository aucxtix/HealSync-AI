"""Additive SQLite migrations preserving all 12 existing `mediconnect` tables."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import bcrypt

from mediconnect.db import init_db
from mediconnect.email_policy import init_email_governance_schema
from mediconnect.email_templates import seed_email_templates
from mediconnect.email_conversations import init_conversation_schema

EXTENDED_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('patient', 'doctor', 'pharmacist', 'lab_tech', 'admin', 'bot')),
    password_hash TEXT NOT NULL,
    linked_entity_id TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'suspended', 'deletion_requested')),
    phone TEXT NOT NULL DEFAULT '',
    notification_prefs TEXT NOT NULL DEFAULT '{"email": true, "reminders": true, "voice_preview": true}',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS revoked_tokens (
    jti TEXT PRIMARY KEY,
    revoked_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS password_reset_tokens (
    token TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    used INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS medical_profiles (
    patient_id TEXT PRIMARY KEY,
    medical_history TEXT NOT NULL DEFAULT '',
    allergies TEXT NOT NULL DEFAULT '',
    current_symptoms TEXT NOT NULL DEFAULT '',
    blood_group TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS clinical_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    note_id TEXT UNIQUE NOT NULL,
    patient_id TEXT NOT NULL,
    doctor_id TEXT NOT NULL,
    appointment_task_id TEXT NOT NULL DEFAULT '',
    note_text TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS prescription_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id TEXT UNIQUE NOT NULL,
    task_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    doctor_id TEXT NOT NULL,
    patient_id TEXT NOT NULL,
    payload TEXT NOT NULL,
    change_reason TEXT NOT NULL DEFAULT 'Initial prescription',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS ambulance_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT UNIQUE NOT NULL,
    patient_id TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'high',
    location TEXT NOT NULL,
    emergency_contact TEXT NOT NULL DEFAULT '',
    hospital_destination TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'requested'
        CHECK (status IN ('requested', 'awaiting_dispatch', 'confirmed', 'en_route', 'arrived', 'completed', 'cancelled', 'failed')),
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS report_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_id TEXT UNIQUE NOT NULL,
    lab_id TEXT NOT NULL,
    patient_id TEXT NOT NULL,
    stored_path TEXT NOT NULL,
    original_name TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    uploaded_by TEXT NOT NULL,
    reviewed_by_doctor TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS collection_assignments (
    task_id TEXT PRIMARY KEY,
    tech_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'assigned'
        CHECK (status IN ('assigned', 'accepted', 'sample_collected', 'processing', 'completed', 'cancelled')),
    scheduled_time TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS account_deletion_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id TEXT UNIQUE NOT NULL,
    user_id TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS platform_feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    feedback_id TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL DEFAULT '',
    user_role TEXT NOT NULL,
    rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
    category TEXT NOT NULL,
    message TEXT NOT NULL,
    contact_email TEXT NOT NULL DEFAULT '',
    public_consent INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pending',
    admin_note TEXT NOT NULL DEFAULT '',
    reviewed_by TEXT NOT NULL DEFAULT '',
    reviewed_at TEXT NOT NULL DEFAULT '',
    client_fingerprint TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_tasks_patient_status ON tasks(patient_id, status);
CREATE INDEX IF NOT EXISTS idx_tasks_type_status ON tasks(type, status);
CREATE INDEX IF NOT EXISTS idx_audit_created ON audit_log(created_at);
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);
CREATE INDEX IF NOT EXISTS idx_feedback_status_consent ON platform_feedback(status, public_consent, created_at);
"""


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def init_platform_db(db_path: str | Path, seed_demo: bool = True) -> sqlite3.Connection:
    """Initialize existing 12 `mediconnect` tables + additive platform tables without losing data."""
    conn = init_db(db_path, seed=seed_demo)
    conn.executescript(EXTENDED_SCHEMA_SQL)
    init_email_governance_schema(conn)
    seed_email_templates(conn)
    init_conversation_schema(conn)
    _ensure_doctor_extra_columns(conn)
    _ensure_lab_extra_columns(conn)
    if seed_demo:
        seed_demo_accounts(conn)
    conn.commit()
    return conn


def _ensure_lab_extra_columns(conn: sqlite3.Connection) -> None:
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(labs)").fetchall()}
    if "patient_summary" not in cols:
        conn.execute("ALTER TABLE labs ADD COLUMN patient_summary TEXT NOT NULL DEFAULT ''")
    conn.commit()


def _ensure_doctor_extra_columns(conn: sqlite3.Connection) -> None:
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(doctors)").fetchall()}
    if "qualification" not in cols:
        conn.execute("ALTER TABLE doctors ADD COLUMN qualification TEXT NOT NULL DEFAULT 'MBBS, MD'")
    if "bio" not in cols:
        conn.execute("ALTER TABLE doctors ADD COLUMN bio TEXT NOT NULL DEFAULT 'Continuity-of-care specialist'")
    conn.commit()


DEMO_ACCOUNTS = [
    ("USR_PAT_1", "furatixxx@gmail.com", "Aarav Sharma", "patient", "Patient@123", "P001"),
    ("USR_PAT_2", "priya@healsync.demo", "Priya Nair", "patient", "Patient@123", "P002"),
    ("USR_DOC_1", "mediconnect.doctor7@gmail.com", "Dr. Asha Mehta", "doctor", "Doctor@123", "D001"),
    ("USR_DOC_2", "rohan@healsync.demo", "Dr. Rohan Verma", "doctor", "Doctor@123", "D002"),
    ("USR_PHARM_1", "mediconnect.pharma07@gmail.com", "CityCare Pharmacy", "pharmacist", "Pharma@123", "PH001"),
    ("USR_TECH_1", "mediconnect.labtech@gmail.com", "Ravi Patil", "lab_tech", "LabTech@123", "TECH01"),
    ("USR_ADMIN_1", "mediconnect.system.agent@gmail.com", "HealSync Admin", "admin", "Admin@123", "ADMIN01"),
    ("USR_BOT_1", "bot@healsync.internal", "HealSync Orchestrator Bot", "bot", "DisabledBotLogin!99", "BOT01"),
]


def seed_demo_accounts(conn: sqlite3.Connection) -> None:
    """Seed safe demo-only login accounts linked to existing domain entities."""
    for user_id, email, name, role, raw_pw, linked_id in DEMO_ACCOUNTS:
        by_id = conn.execute("SELECT user_id, email FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if by_id:
            if by_id["email"] != email:
                conn.execute("UPDATE users SET email = ? WHERE user_id = ?", (email, user_id))
            continue
        by_email = conn.execute("SELECT 1 FROM users WHERE lower(email) = lower(?)", (email,)).fetchone()
        if not by_email:
            conn.execute(
                "INSERT INTO users (user_id, email, name, role, password_hash, linked_entity_id, status) "
                "VALUES (?, ?, ?, ?, ?, ?, 'active')",
                (user_id, email, name, role, hash_password(raw_pw), linked_id),
            )

    # Seed medical profile for P001 if absent
    mp = conn.execute("SELECT 1 FROM medical_profiles WHERE patient_id = 'P001'").fetchone()
    if not mp:
        conn.execute(
            "INSERT INTO medical_profiles (patient_id, medical_history, allergies, current_symptoms, blood_group) "
            "VALUES ('P001', 'Seasonal viral fever history (2025)', 'No known drug allergies', 'Mild evening fatigue', 'O+')"
        )

    # Ensure existing active prescriptions have an initial version record
    prescs = conn.execute("SELECT * FROM tasks WHERE type = 'prescription'").fetchall()
    for p in prescs:
        pv = conn.execute(
            "SELECT 1 FROM prescription_versions WHERE task_id = ? AND version = 1",
            (p["task_id"],),
        ).fetchone()
        if not pv:
            conn.execute(
                "INSERT INTO prescription_versions (version_id, task_id, version, doctor_id, patient_id, payload, change_reason) "
                "VALUES (?, ?, 1, ?, ?, ?, 'Initial doctor prescription')",
                (f"PV_{p['task_id']}_1", p["task_id"], p["doctor_id"] or "D001", p["patient_id"], p["payload"] or json.dumps({})),
            )
    # Seed realistic clinical notes, sample collection assignment, and sponsorship pool entries
    if conn.execute("SELECT COUNT(*) FROM clinical_notes").fetchone()[0] == 0:
        conn.execute(
            "INSERT INTO clinical_notes (note_id, patient_id, doctor_id, appointment_task_id, note_text) "
            "VALUES ('NOTE_DEMO_1', 'P001', 'D001', '', 'Patient presented with mild seasonal fever. Advised hydration, rest, and Paracetamol 500mg after meals. Follow up in 5 days.')"
        )
    if conn.execute("SELECT COUNT(*) FROM collection_assignments").fetchone()[0] == 0:
        conn.execute(
            "INSERT OR IGNORE INTO collection_assignments (task_id, tech_id, status, scheduled_time) "
            "VALUES ('T_TEST_1', 'TECH01', 'assigned', 'Tomorrow 09:00-11:00')"
        )
    if conn.execute("SELECT COUNT(*) FROM sponsorship_pool").fetchone()[0] == 0:
        conn.executemany(
            "INSERT INTO sponsorship_pool (sponsor_patient_id, amount, beneficiary_patient_id) VALUES (?, ?, ?)",
            [
                ("P001", 250.0, "P002"),
                ("P002", 150.0, ""),
            ],
        )
    if conn.execute("SELECT COUNT(*) FROM recovery_checkins").fetchone()[0] == 0:
        conn.execute(
            "INSERT INTO recovery_checkins (patient_id, raw_text, trend, residual_symptom, severity, follow_up) "
            "VALUES ('P001', 'Fever came down from yesterday, feeling much more energetic today.', 'Improving', 'Mild fatigue', 'Mild', 'Continue monitoring and rest')"
        )
    conn.commit()
