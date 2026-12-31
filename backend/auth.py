"""JWT authentication, bcrypt verification, rate limiting, and server-side RBAC."""

from __future__ import annotations

import datetime as dt
import sqlite3
import time
import uuid
from collections import defaultdict
from typing import Any, Callable

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from mediconnect.db import log_audit

from .config import BOT_API_KEY, DB_PATH, JWT_EXPIRE_HOURS, JWT_SECRET
from .schema import init_platform_db

bearer_scheme = HTTPBearer(auto_error=False)

_RATE_BUCKETS: dict[str, list[float]] = defaultdict(list)


def check_rate_limit(key: str, max_requests: int = 30, window_seconds: int = 60) -> None:
    now = time.time()
    bucket = [t for t in _RATE_BUCKETS[key] if now - t < window_seconds]
    if len(bucket) >= max_requests:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests. Please wait a moment and try again.",
        )
    bucket.append(now)
    _RATE_BUCKETS[key] = bucket


def get_db() -> sqlite3.Connection:
    conn = init_platform_db(DB_PATH, seed_demo=True)
    try:
        yield conn
    finally:
        conn.close()


def create_access_token(user: dict[str, Any]) -> tuple[str, str]:
    jti = uuid.uuid4().hex
    now = dt.datetime.now(dt.timezone.utc)
    exp = now + dt.timedelta(hours=JWT_EXPIRE_HOURS)
    payload = {
        "sub": user["user_id"],
        "email": user["email"],
        "role": user["role"],
        "linked_entity_id": user["linked_entity_id"],
        "jti": jti,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm="HS256")
    return token, jti


def get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    x_bot_key: str | None = Header(default=None),
    conn: sqlite3.Connection = Depends(get_db),
) -> dict[str, Any]:
    # Restricted internal service identity via X-Bot-Key
    if x_bot_key:
        if x_bot_key != BOT_API_KEY:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid bot service key.")
        bot = conn.execute("SELECT * FROM users WHERE role = 'bot' LIMIT 1").fetchone()
        if bot:
            return dict(bot)
        return {
            "user_id": "USR_BOT_1",
            "email": "bot@healsync.internal",
            "name": "HealSync Orchestrator Bot",
            "role": "bot",
            "linked_entity_id": "BOT01",
            "status": "active",
        }

    token = creds.credentials if creds else request.cookies.get("healsync_token")
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session token.") from exc

    revoked = conn.execute("SELECT 1 FROM revoked_tokens WHERE jti = ?", (payload.get("jti", ""),)).fetchone()
    if revoked:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session has been logged out.")

    user = conn.execute("SELECT * FROM users WHERE user_id = ?", (payload.get("sub", ""),)).fetchone()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account not found.")
    if user["status"] == "suspended":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is suspended.")

    user_dict = dict(user)
    user_dict["_jti"] = payload.get("jti", "")
    user_dict.pop("password_hash", None)
    return user_dict


def require_roles(*allowed_roles: str) -> Callable[..., dict[str, Any]]:
    def _dep(user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
        if user["role"] not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied for role '{user['role']}'. Required: {', '.join(allowed_roles)}.",
            )
        return user

    return _dep


def ensure_patient_access(conn: sqlite3.Connection, user: dict[str, Any], patient_id: str) -> None:
    """Enforce object-level authorization for patient records."""
    role = user["role"]
    if role == "admin":
        return
    if role == "patient":
        if user["linked_entity_id"] != patient_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot access another patient's record.")
        return
    if role == "doctor":
        patient = conn.execute("SELECT treating_doctor_id FROM patients WHERE patient_id = ?", (patient_id,)).fetchone()
        if not patient or patient["treating_doctor_id"] != user["linked_entity_id"]:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Patient is not assigned to this doctor.")
        return
    if role == "lab_tech":
        assigned = conn.execute(
            "SELECT 1 FROM collection_assignments ca JOIN tasks t ON t.task_id = ca.task_id "
            "WHERE ca.tech_id = ? AND t.patient_id = ? LIMIT 1",
            (user["linked_entity_id"], patient_id),
        ).fetchone()
        if not assigned:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Patient is not assigned to this technician.")
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access to patient record denied.")


def audit_actor(conn: sqlite3.Connection, user: dict[str, Any], action: str, entity: str, details: str = "") -> None:
    log_audit(conn, f"{user['role']}:{user['user_id']}", action, entity, details)
