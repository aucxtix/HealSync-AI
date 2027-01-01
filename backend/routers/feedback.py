"""Platform feedback collection & Admin moderation router for HealSync AI."""
from __future__ import annotations

import hashlib
import re
import uuid
from datetime import datetime, timezone
import sqlite3
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, field_validator

from ..auth import audit_actor, check_rate_limit, get_db, require_roles

router = APIRouter(tags=["feedback"])

ALLOWED_FEEDBACK_ROLES = {
    "Patient",
    "Doctor",
    "Pharmacist",
    "Lab Technician",
    "Caregiver / Family",
    "Healthcare Administrator",
    "Visitor / Evaluator",
}

ALLOWED_FEEDBACK_CATEGORIES = {
    "Overall Experience",
    "User Interface",
    "Doctor Consultation",
    "Pharmacy Services",
    "Diagnostic Services",
    "Reminders",
    "Technical Issue",
    "Suggestion",
    "Other",
}

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class FeedbackSubmissionRequest(BaseModel):
    name: str = Field(default="", max_length=100)
    user_role: str = Field(..., min_length=2, max_length=50)
    rating: int = Field(..., ge=1, le=5)
    category: str = Field(..., min_length=2, max_length=50)
    message: str = Field(..., min_length=10, max_length=2000)
    contact_email: str = Field(default="", max_length=160)
    public_consent: bool = Field(default=False)

    @field_validator("name", "user_role", "category", "message", "contact_email", mode="before")
    @classmethod
    def _strip_strings(cls, value: object) -> str:
        return str(value or "").strip()

    @field_validator("user_role")
    @classmethod
    def _validate_role(cls, value: str) -> str:
        if value not in ALLOWED_FEEDBACK_ROLES:
            raise ValueError(f"Unsupported user role. Choose one of: {', '.join(sorted(ALLOWED_FEEDBACK_ROLES))}")
        return value

    @field_validator("category")
    @classmethod
    def _validate_category(cls, value: str) -> str:
        if value not in ALLOWED_FEEDBACK_CATEGORIES:
            raise ValueError(
                f"Unsupported feedback category. Choose one of: {', '.join(sorted(ALLOWED_FEEDBACK_CATEGORIES))}"
            )
        return value

    @field_validator("message")
    @classmethod
    def _validate_message(cls, value: str) -> str:
        collapsed = " ".join(value.split())
        if len(collapsed) < 10:
            raise ValueError("Please write at least 10 meaningful characters in your feedback.")
        return collapsed

    @field_validator("contact_email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        if value and not _EMAIL_RE.match(value):
            raise ValueError("Please provide a valid contact email address or leave it blank.")
        return value.lower()


class AdminFeedbackModerationRequest(BaseModel):
    action: Literal["approve", "reject", "hide", "pending"]
    admin_note: str = Field(default="", max_length=400)


@router.post("/api/feedback", status_code=201)
def submit_platform_feedback(
    req: FeedbackSubmissionRequest,
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
):
    """Accept validated feedback from landing page visitors or signed-in users."""
    client_ip = request.client.host if request.client else "unknown"
    check_rate_limit(f"feedback:{client_ip}", max_requests=10, window_seconds=300)

    fingerprint = hashlib.sha256(
        f"{client_ip}|{req.user_role}|{req.category}|{req.message.lower()}".encode("utf-8")
    ).hexdigest()

    feedback_id = f"FB-{uuid.uuid4().hex[:10].upper()}"
    display_name = req.name or "Anonymous User"

    dup = conn.execute(
        """
        SELECT feedback_id FROM platform_feedback
        WHERE client_fingerprint = ?
          AND datetime(created_at) >= datetime('now', '-1 hour')
        LIMIT 1
        """,
        (fingerprint,),
    ).fetchone()
    if dup:
        raise HTTPException(
            status_code=409,
            detail="This exact feedback was already submitted recently. Thank you for helping us improve!",
        )

    conn.execute(
        """
        INSERT INTO platform_feedback (
            feedback_id, name, user_role, rating, category, message,
            contact_email, public_consent, status, client_fingerprint
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
        """,
        (
            feedback_id,
            display_name if req.name else "",
            req.user_role,
            req.rating,
            req.category,
            req.message,
            req.contact_email,
            1 if req.public_consent else 0,
            fingerprint,
        ),
    )
    conn.execute(
        "INSERT INTO audit_log (actor, action, entity, details) VALUES (?, ?, ?, ?)",
        (
            f"feedback:{req.user_role.lower()}",
            "FEEDBACK_SUBMITTED",
            feedback_id,
            f"rating={req.rating} category={req.category} consent={req.public_consent}",
        ),
    )
    conn.commit()

    return {
        "feedback_id": feedback_id,
        "status": "pending",
        "public_consent": req.public_consent,
        "message": (
            "Thank you! Your feedback has been recorded for Admin review before any public display."
            if req.public_consent
            else "Thank you! Your feedback has been recorded privately for the HealSync AI team."
        ),
    }


@router.get("/api/feedback/approved")
def list_approved_public_feedback(
    limit: int = 12,
    conn: sqlite3.Connection = Depends(get_db),
):
    """Return ONLY Admin-approved feedback where the author granted public display consent."""
    safe_limit = max(1, min(limit, 30))
    rows = conn.execute(
        """
        SELECT feedback_id, name, user_role, rating, category, message, created_at
        FROM platform_feedback
        WHERE status = 'approved' AND public_consent = 1
        ORDER BY id DESC
        LIMIT ?
        """,
        (safe_limit,),
    ).fetchall()

    items = [
        {
            "feedback_id": r["feedback_id"],
            "name": r["name"] or "Verified User",
            "user_role": r["user_role"],
            "rating": r["rating"],
            "category": r["category"],
            "message": r["message"],
            "created_at": r["created_at"],
        }
        for r in rows
    ]
    return {"items": items, "count": len(items)}


@router.get("/api/admin/feedback")
def admin_list_feedback(
    status: Optional[str] = None,
    category: Optional[str] = None,
    user: dict = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    """Admin moderation queue with summary counts across all submitted feedback."""
    clauses = []
    params: list[object] = []
    if status and status != "all":
        clauses.append("status = ?")
        params.append(status)
    if category and category != "all":
        clauses.append("category = ?")
        params.append(category)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = conn.execute(
        f"""
        SELECT feedback_id, name, user_role, rating, category, message,
               contact_email, public_consent, status, admin_note,
               reviewed_by, reviewed_at, created_at
        FROM platform_feedback
        {where_sql}
        ORDER BY id DESC
        """,
        tuple(params),
    ).fetchall()
    counts_rows = conn.execute(
        "SELECT status, COUNT(*) AS cnt FROM platform_feedback GROUP BY status"
    ).fetchall()

    summary = {"pending": 0, "approved": 0, "rejected": 0, "hidden": 0}
    for row in counts_rows:
        if row["status"] in summary:
            summary[row["status"]] = int(row["cnt"])
    summary["total"] = sum(summary.values())

    return {
        "items": [
            {
                **dict(r),
                "display_name": r["name"] or "Anonymous User",
                "public_consent": bool(r["public_consent"]),
            }
            for r in rows
        ],
        "summary": summary,
    }


@router.patch("/api/admin/feedback/{feedback_id}")
def admin_moderate_feedback(
    feedback_id: str,
    req: AdminFeedbackModerationRequest,
    user: dict = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    """Approve, reject, or hide submitted feedback. Public display still requires public_consent=1."""
    status_map = {
        "approve": "approved",
        "reject": "rejected",
        "hide": "hidden",
        "pending": "pending",
    }
    next_status = status_map[req.action]
    now = datetime.now(timezone.utc).isoformat()

    row = conn.execute(
        "SELECT feedback_id, public_consent, status FROM platform_feedback WHERE feedback_id = ?",
        (feedback_id,),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Feedback record not found.")

    if next_status == "approved" and not int(row["public_consent"]):
        raise HTTPException(
            status_code=400,
            detail="Cannot publicly approve feedback without the submitter's public display consent.",
        )

    conn.execute(
        """
        UPDATE platform_feedback
        SET status = ?, admin_note = ?, reviewed_by = ?, reviewed_at = ?
        WHERE feedback_id = ?
        """,
        (
            next_status,
            req.admin_note.strip(),
            user.get("email") or user.get("user_id") or "admin",
            now,
            feedback_id,
        ),
    )
    audit_actor(
        conn,
        user,
        f"FEEDBACK_{next_status.upper()}",
        feedback_id,
        req.admin_note.strip(),
    )
    conn.commit()

    return {
        "feedback_id": feedback_id,
        "status": next_status,
        "reviewed_by": user.get("email") or user.get("user_id"),
        "reviewed_at": now,
    }
