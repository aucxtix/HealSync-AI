"""Authentication, profile management, password reset, and account deletion requests."""

from __future__ import annotations

import datetime as dt
import json
import secrets
import sqlite3
import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field

from mediconnect.db import log_audit
from mediconnect.notifications import send_email

from ..auth import (
    audit_actor,
    check_rate_limit,
    create_access_token,
    get_current_user,
    get_db,
)
from ..schema import hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=160)
    password: str = Field(min_length=8, max_length=128)
    location: str = Field(default="Mumbai", min_length=2, max_length=120)
    language: str = Field(default="English", min_length=2, max_length=60)
    phone: str = Field(default="", max_length=32)
    blood_group: str = Field(default="", max_length=16)
    allergies: str = Field(default="", max_length=300)
    medical_history: str = Field(default="", max_length=500)
    current_symptoms: str = Field(default="", max_length=500)
    emergency_contact_name: str = Field(default="", max_length=120)
    emergency_contact_email: str = Field(default="", max_length=160)


class LoginRequest(BaseModel):
    email: str
    password: str


class ProfileUpdateRequest(BaseModel):
    name: str | None = None
    phone: str | None = None
    location: str | None = None
    language: str | None = None
    emergency_contact_name: str | None = None
    emergency_contact_email: str | None = None
    notification_prefs: dict[str, Any] | None = None


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class DeletionRequest(BaseModel):
    reason: str = Field(default="", max_length=500)


def _public_user(conn: sqlite3.Connection, row: dict[str, Any]) -> dict[str, Any]:
    out = {
        "user_id": row["user_id"],
        "email": row["email"],
        "name": row["name"],
        "role": row["role"],
        "linked_entity_id": row["linked_entity_id"],
        "status": row["status"],
        "phone": row.get("phone", ""),
        "notification_prefs": json.loads(row.get("notification_prefs") or "{}"),
        "created_at": row.get("created_at", ""),
    }
    if row["role"] == "patient" and row["linked_entity_id"]:
        p = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (row["linked_entity_id"],)).fetchone()
        if p:
            out["patient"] = dict(p)
    elif row["role"] == "doctor" and row["linked_entity_id"]:
        d = conn.execute("SELECT * FROM doctors WHERE doctor_id = ?", (row["linked_entity_id"],)).fetchone()
        if d:
            out["doctor"] = dict(d)
    elif row["role"] == "lab_tech" and row["linked_entity_id"]:
        t = conn.execute("SELECT * FROM technicians WHERE tech_id = ?", (row["linked_entity_id"],)).fetchone()
        if t:
            out["technician"] = dict(t)
    return out


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, request: Request, response: Response, conn: sqlite3.Connection = Depends(get_db)):
    check_rate_limit(f"reg:{request.client.host if request.client else 'local'}", max_requests=20, window_seconds=60)
    email = body.email.strip().lower()
    if "@" not in email:
        raise HTTPException(status_code=400, detail="Valid email address is required.")

    clean_phone = body.phone.strip()
    if clean_phone:
        digits = "".join(ch for ch in clean_phone if ch.isdigit())
        if len(digits) < 10 or len(digits) > 15:
            raise HTTPException(status_code=400, detail="Please enter a valid 10 to 15 digit phone number.")

    existing = conn.execute("SELECT 1 FROM users WHERE lower(email) = ?", (email,)).fetchone()
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    doc = conn.execute("SELECT doctor_id FROM doctors ORDER BY workload ASC, id ASC LIMIT 1").fetchone()
    treating_doctor_id = doc["doctor_id"] if doc else "D001"
    patient_id = f"P{uuid.uuid4().hex[:6].upper()}"
    user_id = f"USR_{patient_id}"

    conn.execute(
        "INSERT INTO patients (patient_id, name, email, treating_doctor_id, location, language, emergency_contact_name, emergency_contact_email) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            patient_id,
            body.name.strip(),
            email,
            treating_doctor_id,
            body.location.strip(),
            body.language.strip(),
            body.emergency_contact_name.strip(),
            body.emergency_contact_email.strip(),
        ),
    )
    conn.execute(
        "INSERT INTO medical_profiles (patient_id, medical_history, allergies, current_symptoms, blood_group) "
        "VALUES (?, ?, ?, ?, ?)",
        (
            patient_id,
            body.medical_history.strip(),
            body.allergies.strip(),
            body.current_symptoms.strip(),
            body.blood_group.strip(),
        ),
    )
    conn.execute(
        "INSERT INTO users (user_id, email, name, role, password_hash, linked_entity_id, status, phone) "
        "VALUES (?, ?, ?, 'patient', ?, ?, 'active', ?)",
        (user_id, email, body.name.strip(), hash_password(body.password), patient_id, clean_phone),
    )
    log_audit(conn, user_id, "auth_register", patient_id, f"Registered patient {email}")
    conn.commit()

    # Send welcome email immediately to any newly registered patient email
    try:
        from mediconnect.notifications import send_email

        send_email(
            conn,
            recipient=email,
            subject="Welcome to HealSync AI — Account Created",
            body=(
                f"Hello {body.name.strip()},\n\n"
                f"Your HealSync AI patient account ({patient_id}) has been created successfully.\n"
                "You can now book consultations with Admin-verified doctors, manage prescriptions and pharmacy consent, "
                "upload lab reports, and receive smart medication reminders.\n\n"
                "— System Support | HealSync AI"
            ),
            category="welcome",
            sender_role="system",
        )
    except Exception:
        pass

    user_row = dict(conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone())
    token, _ = create_access_token(user_row)
    response.set_cookie("healsync_token", token, httponly=True, samesite="lax", max_age=86400)
    return {"access_token": token, "token_type": "bearer", "user": _public_user(conn, user_row)}


@router.post("/login")
def login(body: LoginRequest, request: Request, response: Response, conn: sqlite3.Connection = Depends(get_db)):
    check_rate_limit(f"login:{request.client.host if request.client else 'local'}", max_requests=40, window_seconds=60)
    email = body.email.strip().lower()
    row = conn.execute("SELECT * FROM users WHERE lower(email) = ?", (email,)).fetchone()
    if not row or row["role"] == "bot" or not verify_password(body.password, row["password_hash"]):
        log_audit(conn, email or "unknown", "auth_login_failed", "users", "Invalid credentials")
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if row["status"] == "suspended":
        log_audit(conn, row["user_id"], "auth_login_blocked", row["user_id"], "Account suspended")
        raise HTTPException(status_code=403, detail="This account is suspended. Contact an administrator.")

    user_dict = dict(row)
    token, _ = create_access_token(user_dict)
    response.set_cookie("healsync_token", token, httponly=True, samesite="lax", max_age=86400)
    log_audit(conn, f"{row['role']}:{row['user_id']}", "auth_login_success", row["user_id"], "Session issued")
    return {"access_token": token, "token_type": "bearer", "user": _public_user(conn, user_dict)}


@router.post("/logout")
def logout(response: Response, user: dict[str, Any] = Depends(get_current_user), conn: sqlite3.Connection = Depends(get_db)):
    jti = user.get("_jti", "")
    if jti:
        conn.execute("INSERT OR IGNORE INTO revoked_tokens (jti) VALUES (?)", (jti,))
        conn.commit()
    response.delete_cookie("healsync_token")
    audit_actor(conn, user, "auth_logout", user["user_id"], "Session revoked")
    return {"ok": True}


@router.get("/me")
def me(user: dict[str, Any] = Depends(get_current_user), conn: sqlite3.Connection = Depends(get_db)):
    return _public_user(conn, user)


@router.patch("/me")
def update_me(body: ProfileUpdateRequest, user: dict[str, Any] = Depends(get_current_user), conn: sqlite3.Connection = Depends(get_db)):
    updates = []
    params: list[Any] = []
    if body.name is not None:
        updates.append("name = ?")
        params.append(body.name.strip())
    if body.phone is not None:
        updates.append("phone = ?")
        params.append(body.phone.strip())
    if body.notification_prefs is not None:
        updates.append("notification_prefs = ?")
        params.append(json.dumps(body.notification_prefs))
    if updates:
        updates.append("updated_at = datetime('now')")
        params.append(user["user_id"])
        conn.execute(f"UPDATE users SET {', '.join(updates)} WHERE user_id = ?", params)

    if user["role"] == "patient" and user["linked_entity_id"]:
        p_updates, p_params = [], []
        for col, val in [
            ("name", body.name),
            ("location", body.location),
            ("language", body.language),
            ("emergency_contact_name", body.emergency_contact_name),
            ("emergency_contact_email", body.emergency_contact_email),
        ]:
            if val is not None:
                p_updates.append(f"{col} = ?")
                p_params.append(val.strip())
        if p_updates:
            p_params.append(user["linked_entity_id"])
            conn.execute(f"UPDATE patients SET {', '.join(p_updates)} WHERE patient_id = ?", p_params)

    conn.commit()
    audit_actor(conn, user, "profile_updated", user["user_id"], "Updated account profile")
    refreshed = dict(conn.execute("SELECT * FROM users WHERE user_id = ?", (user["user_id"],)).fetchone())
    return _public_user(conn, refreshed)


@router.post("/forgot-password")
def forgot_password(body: ForgotPasswordRequest, conn: sqlite3.Connection = Depends(get_db)):
    email = body.email.strip().lower()
    row = conn.execute("SELECT * FROM users WHERE lower(email) = ?", (email,)).fetchone()
    if row and row["role"] != "bot":
        token = secrets.token_urlsafe(24)
        exp = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=1)).isoformat(timespec="seconds")
        conn.execute(
            "INSERT INTO password_reset_tokens (token, user_id, expires_at) VALUES (?, ?, ?)",
            (token, row["user_id"], exp),
        )
        conn.commit()
        send_email(
            conn,
            row["email"],
            "HealSync AI: Password Reset Request",
            f"Use this reset token within 1 hour:\n\n{token}\n",
            category="password_reset",
        )
        log_audit(conn, row["user_id"], "password_reset_requested", row["user_id"], "Reset token generated")
    return {"message": "If that account exists, a password reset token has been generated and sent."}


@router.post("/reset-password")
def reset_password(body: ResetPasswordRequest, conn: sqlite3.Connection = Depends(get_db)):
    row = conn.execute(
        "SELECT * FROM password_reset_tokens WHERE token = ? AND used = 0", (body.token.strip(),)
    ).fetchone()
    if not row:
        raise HTTPException(status_code=400, detail="Invalid or already used reset token.")
    exp = dt.datetime.fromisoformat(row["expires_at"])
    if exp < dt.datetime.now(dt.timezone.utc):
        raise HTTPException(status_code=400, detail="Reset token has expired.")

    conn.execute(
        "UPDATE users SET password_hash = ?, updated_at = datetime('now') WHERE user_id = ?",
        (hash_password(body.new_password), row["user_id"]),
    )
    conn.execute("UPDATE password_reset_tokens SET used = 1 WHERE token = ?", (row["token"],))
    log_audit(conn, row["user_id"], "password_reset_completed", row["user_id"], "Password changed")
    conn.commit()
    return {"message": "Password has been reset successfully."}


@router.post("/request-deletion")
def request_deletion(
    body: DeletionRequest,
    user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    if user["role"] == "admin":
        active_admins = conn.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'admin' AND status = 'active'"
        ).fetchone()[0]
        if active_admins <= 1:
            raise HTTPException(status_code=400, detail="Cannot request deletion of the last active super-admin.")

    req_id = f"DEL_{uuid.uuid4().hex[:8].upper()}"
    conn.execute(
        "INSERT INTO account_deletion_requests (request_id, user_id, reason) VALUES (?, ?, ?)",
        (req_id, user["user_id"], body.reason.strip()),
    )
    conn.execute("UPDATE users SET status = 'deletion_requested' WHERE user_id = ?", (user["user_id"],))
    audit_actor(conn, user, "account_deletion_requested", user["user_id"], body.reason.strip())
    conn.commit()
    return {"request_id": req_id, "status": "pending"}
