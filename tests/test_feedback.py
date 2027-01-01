"""Tests for platform feedback submission, validation, consent enforcement, and Admin moderation."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app import app  # noqa: E402
from backend.schema import init_platform_db  # noqa: E402


def _setup_client(tmp_path: Path) -> TestClient:
    db_path = tmp_path / "test_feedback.db"
    os.environ["HEALSYNC_DB_PATH"] = str(db_path)
    import backend.config as cfg
    import backend.auth as auth_mod

    cfg.DB_PATH = db_path
    auth_mod.DB_PATH = db_path
    init_platform_db(db_path, seed_demo=True)
    return TestClient(app)


def _login_admin(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/auth/login",
        json={"email": "mediconnect.system.agent@gmail.com", "password": "Admin@123"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_feedback_validation_submission_and_moderation_flow(tmp_path: Path):
    client = _setup_client(tmp_path)

    # 1. Invalid short message rejected cleanly
    bad = client.post(
        "/api/feedback",
        json={
            "name": "Test User",
            "user_role": "Patient",
            "rating": 5,
            "category": "User Interface",
            "message": "Too short",
            "public_consent": True,
        },
    )
    assert bad.status_code == 422

    # 2. Valid submission with public consent starts pending (hidden from public API)
    ok = client.post(
        "/api/feedback",
        headers={"X-Test-Client": "1"},
        json={
            "name": "Ananya R.",
            "user_role": "Patient",
            "rating": 5,
            "category": "Pharmacy Services",
            "message": "Clear consent prompt before forwarding my prescription to a verified pharmacy.",
            "contact_email": "ananya@example.com",
            "public_consent": True,
        },
    )
    assert ok.status_code == 201, ok.text
    fb_id = ok.json()["feedback_id"]
    assert ok.json()["status"] == "pending"

    # 3. Duplicate submission within 1 hour blocked cleanly (HTTP 409)
    dup = client.post(
        "/api/feedback",
        headers={"X-Test-Client": "2"},
        json={
            "name": "Ananya R.",
            "user_role": "Patient",
            "rating": 5,
            "category": "Pharmacy Services",
            "message": "Clear consent prompt before forwarding my prescription to a verified pharmacy.",
            "contact_email": "ananya@example.com",
            "public_consent": True,
        },
    )
    assert dup.status_code == 409

    # 4. Private submission (no public consent)
    priv = client.post(
        "/api/feedback",
        headers={"X-Test-Client": "3"},
        json={
            "name": "",
            "user_role": "Doctor",
            "rating": 4,
            "category": "Doctor Consultation",
            "message": "Prescription digital confirmation flow is clear and reliable.",
            "contact_email": "",
            "public_consent": False,
        },
    )
    assert priv.status_code == 201
    priv_id = priv.json()["feedback_id"]

    # 5. Public feed has 0 items before Admin approves
    pub_before = client.get("/api/feedback/approved")
    assert pub_before.status_code == 200
    assert pub_before.json()["count"] == 0

    # 6. Admin queue requires admin RBAC
    unauth = client.get("/api/admin/feedback")
    assert unauth.status_code == 401

    headers = _login_admin(client)
    queue = client.get("/api/admin/feedback", headers=headers)
    assert queue.status_code == 200
    assert queue.json()["summary"]["pending"] == 2

    # 7. Admin cannot approve feedback that lacks public consent
    no_consent = client.patch(
        f"/api/admin/feedback/{priv_id}",
        headers=headers,
        json={"action": "approve", "admin_note": "Trying to publish"},
    )
    assert no_consent.status_code == 400

    # 8. Admin approves consented feedback -> appears in public feed without leaking contact_email
    approved = client.patch(
        f"/api/admin/feedback/{fb_id}",
        headers=headers,
        json={"action": "approve", "admin_note": "Verified genuine feedback"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    pub_after = client.get("/api/feedback/approved")
    assert pub_after.status_code == 200
    assert pub_after.json()["count"] == 1
    item = pub_after.json()["items"][0]
    assert item["feedback_id"] == fb_id
    assert item["name"] == "Ananya R."
    assert "contact_email" not in item

    # 9. Admin hides feedback -> removed from public feed
    hidden = client.patch(
        f"/api/admin/feedback/{fb_id}",
        headers=headers,
        json={"action": "hide", "admin_note": "Temporarily hidden"},
    )
    assert hidden.status_code == 200
    assert client.get("/api/feedback/approved").json()["count"] == 0
