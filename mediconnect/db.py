"""SQLite persistence layer for HealSync AI (Continuity of Care Platform)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS patients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    treating_doctor_id TEXT NOT NULL,
    location TEXT NOT NULL DEFAULT 'Mumbai',
    language TEXT NOT NULL DEFAULT 'English',
    emergency_contact_name TEXT NOT NULL DEFAULT '',
    emergency_contact_email TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS doctors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    specialty TEXT NOT NULL,
    email TEXT NOT NULL,
    location TEXT NOT NULL DEFAULT 'Mumbai',
    languages TEXT NOT NULL DEFAULT 'English,Hindi',
    workload INTEGER NOT NULL DEFAULT 0,
    opd_schedule TEXT NOT NULL DEFAULT 'Mon-Fri 09:00-13:00'
);

CREATE TABLE IF NOT EXISTS slots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slot_id TEXT UNIQUE NOT NULL,
    doctor_id TEXT NOT NULL,
    slot_time TEXT NOT NULL,
    visit_type TEXT NOT NULL DEFAULT 'teleconsultation',
    is_booked INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS stock (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pharmacy_id TEXT NOT NULL,
    pharmacy_name TEXT NOT NULL,
    pharmacy_email TEXT NOT NULL DEFAULT 'mediconnect.pharma07@gmail.com',
    medicine TEXT NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS technicians (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tech_id TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    area TEXT NOT NULL,
    available INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS labs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    lab_id TEXT UNIQUE NOT NULL,
    patient_id TEXT NOT NULL,
    treating_doctor_id TEXT NOT NULL,
    test_name TEXT NOT NULL,
    lab_verified INTEGER NOT NULL DEFAULT 0,
    summary TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT UNIQUE NOT NULL,
    session_id TEXT NOT NULL DEFAULT '',
    patient_id TEXT NOT NULL,
    doctor_id TEXT NOT NULL DEFAULT '',
    type TEXT NOT NULL,
    status TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    payload TEXT NOT NULL DEFAULT '{}',
    deadline TEXT NOT NULL DEFAULT '',
    dedupe_key TEXT NOT NULL DEFAULT '',
    failure_type TEXT NOT NULL DEFAULT '',
    attempts INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS adherence_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    patient_id TEXT NOT NULL,
    medicine TEXT NOT NULL,
    response TEXT NOT NULL,
    reason TEXT NOT NULL DEFAULT '',
    escalated INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS recovery_checkins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    patient_id TEXT NOT NULL,
    raw_text TEXT NOT NULL,
    trend TEXT NOT NULL,
    residual_symptom TEXT NOT NULL DEFAULT '',
    severity TEXT NOT NULL DEFAULT 'Mild',
    follow_up TEXT NOT NULL DEFAULT 'Continue monitoring'
);

CREATE TABLE IF NOT EXISTS sponsorship_pool (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    sponsor_patient_id TEXT NOT NULL,
    amount REAL NOT NULL,
    beneficiary_patient_id TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS email_outbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    sender_role TEXT NOT NULL DEFAULT 'system',
    sender_email TEXT NOT NULL DEFAULT '',
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    category TEXT NOT NULL DEFAULT 'general',
    delivery_status TEXT NOT NULL DEFAULT 'queued'
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    entity TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT ''
);
"""


def get_connection(db_path: str | Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str | Path, seed: bool = True) -> sqlite3.Connection:
    conn = get_connection(db_path)
    conn.executescript(SCHEMA_SQL)
    if seed:
        seed_demo_data(conn)
    conn.commit()
    return conn


def seed_demo_data(conn: sqlite3.Connection) -> None:
    """Insert demo data once if tables are empty."""
    if conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0] > 0:
        return

    conn.executemany(
        "INSERT INTO patients (patient_id, name, email, treating_doctor_id, location, language, emergency_contact_name, emergency_contact_email) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [
            ("P001", "Aarav Sharma", "furatixxx@gmail.com", "D001", "Mumbai", "Hindi", "Meera Sharma", "mediconnect.system.agent@gmail.com"),
            ("P002", "Priya Nair", "priya@example.com", "D002", "Bengaluru", "English", "Kiran Nair", "kiran.emergency@example.com"),
        ],
    )
    conn.executemany(
        "INSERT INTO doctors (doctor_id, name, specialty, email, location, languages, workload, opd_schedule) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [
            ("D001", "Dr. Asha Mehta", "General Medicine", "mediconnect.doctor7@gmail.com", "Mumbai", "English,Hindi,Marathi", 2, "Mon-Sat 09:30-13:00 (OPD Room 12)"),
            ("D002", "Dr. Rohan Verma", "Cardiology", "rohan.verma@example.com", "Bengaluru", "English,Hindi,Kannada", 4, "Tue-Fri 14:00-17:30 (OPD Room 4)"),
            ("D003", "Dr. Neha Kulkarni", "Pediatrics", "neha.kulkarni@example.com", "Pune", "English,Hindi,Marathi", 1, "Mon-Fri 10:00-14:00 (OPD Room 7)"),
            ("D004", "Dr. Vikram Deshmukh", "Dermatology", "vikram.deshmukh@example.com", "Mumbai", "English,Hindi,Gujarati", 3, "Wed-Sat 11:00-15:00 (OPD Room 9)"),
        ],
    )
    conn.executemany(
        "INSERT INTO slots (slot_id, doctor_id, slot_time, visit_type, is_booked) VALUES (?, ?, ?, ?, ?)",
        [
            ("S001", "D001", "2026-12-31 10:00", "teleconsultation", 0),
            ("S002", "D001", "2026-12-31 11:00", "opd", 0),
            ("S003", "D002", "2027-01-02 14:30", "teleconsultation", 0),
            ("S004", "D001", "2027-01-03 16:00", "teleconsultation", 0),
            ("S005", "D003", "2027-01-04 10:30", "opd", 0),
            ("S006", "D004", "2027-01-04 12:15", "teleconsultation", 0),
        ],
    )
    conn.executemany(
        "INSERT INTO stock (pharmacy_id, pharmacy_name, pharmacy_email, medicine, quantity) VALUES (?, ?, ?, ?, ?)",
        [
            ("PH001", "CityCare Pharmacy", "mediconnect.pharma07@gmail.com", "Paracetamol 500mg", 20),
            ("PH001", "CityCare Pharmacy", "mediconnect.pharma07@gmail.com", "DemoMed 100mg", 0),
            ("PH001", "CityCare Pharmacy", "mediconnect.pharma07@gmail.com", "Cetirizine 10mg", 45),
            ("PH001", "CityCare Pharmacy", "mediconnect.pharma07@gmail.com", "Pantoprazole 40mg", 4),
            ("PH001", "CityCare Pharmacy", "mediconnect.pharma07@gmail.com", "ORS Electral Sachet", 60),
            ("PH002", "HealthPlus Pharmacy", "mediconnect.pharma07@gmail.com", "DemoMed-Sub 100mg", 15),
            ("PH002", "HealthPlus Pharmacy", "mediconnect.pharma07@gmail.com", "Amoxicillin 250mg", 10),
            ("PH002", "HealthPlus Pharmacy", "mediconnect.pharma07@gmail.com", "Azithromycin 500mg", 3),
            ("PH002", "HealthPlus Pharmacy", "mediconnect.pharma07@gmail.com", "Metformin 500mg", 35),
            ("PH002", "HealthPlus Pharmacy", "mediconnect.pharma07@gmail.com", "Vitamin D3 60000 IU", 18),
        ],
    )
    conn.executemany(
        "INSERT INTO technicians (tech_id, name, area, available) VALUES (?, ?, ?, ?)",
        [
            ("TECH01", "Ravi Patil", "Mumbai", 1),
            ("TECH02", "Sneha Rao", "Bengaluru", 1),
            ("TECH03", "Siddharth Joshi", "Pune", 1),
        ],
    )
    conn.executemany(
        "INSERT INTO labs (lab_id, patient_id, treating_doctor_id, test_name, lab_verified, summary) VALUES (?, ?, ?, ?, ?, ?)",
        [
            ("L001", "P001", "D001", "Complete Blood Count", 1, "Lab-verified CBC report — WBC and Hemoglobin within normal range"),
            ("L002", "P001", "D001", "Lipid Profile", 0, "Pending lab verification"),
            ("L003", "P001", "D001", "Thyroid Profile (TSH)", 1, "Lab-verified TSH 2.4 uIU/mL"),
            ("L004", "P002", "D002", "HbA1c Glycated Hemoglobin", 1, "Lab-verified HbA1c 5.6%"),
        ],
    )
    conn.executemany(
        "INSERT INTO tasks (task_id, session_id, patient_id, doctor_id, type, status, summary, payload, deadline) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (
                "T_PRESC_1",
                "",
                "P001",
                "D001",
                "prescription",
                "active",
                "prescription: Paracetamol 500mg",
                json.dumps({"item": "Paracetamol 500mg", "quantity": 10, "notes": "After meals"}),
                "2027-01-30T00:00:00+00:00",
            ),
            (
                "T_TEST_1",
                "",
                "P001",
                "D001",
                "test_order",
                "active",
                "test_order: Lipid Profile",
                json.dumps({"item": "Lipid Profile", "quantity": 1, "notes": "Fasting"}),
                "2027-01-30T00:00:00+00:00",
            ),
        ],
    )
    conn.commit()


def log_audit(conn: sqlite3.Connection, actor: str, action: str, entity: str, details: str = "") -> None:
    conn.execute(
        "INSERT INTO audit_log (actor, action, entity, details) VALUES (?, ?, ?, ?)",
        (actor, action, entity, details),
    )
    conn.commit()
