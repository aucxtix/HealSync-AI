"""End-to-end tests for Admin onboarding verification, Rx pharmacy consent, and smart reminders."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app import app
from backend.schema import init_platform_db


class TestContinuityMasterUpdate(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test_continuity.db"
        os.environ["HEALSYNC_DB"] = str(self.db_path)
        import backend.config as cfg
        import backend.auth as auth_mod

        cfg.DB_PATH = self.db_path
        auth_mod.DB_PATH = self.db_path
        conn = init_platform_db(self.db_path, seed_demo=True)
        conn.close()
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _login(self, email: str, password: str) -> dict[str, str]:
        resp = self.client.post("/api/auth/login", json={"email": email, "password": password})
        self.assertEqual(resp.status_code, 200, resp.text)
        return {"Authorization": f"Bearer {resp.json()['access_token']}"}

    def test_admin_physical_verification_requires_interview_notes(self) -> None:
        admin_h = self._login("mediconnect.system.agent@gmail.com", "Admin@123")
        # Missing credentials_ref & interview_notes -> 400
        bad = self.client.post(
            "/api/continuity/verifications/approve",
            headers=admin_h,
            json={"entity_type": "doctor", "entity_id": "D999", "display_name": "Dr. Test"},
        )
        self.assertEqual(bad.status_code, 400)

        # Valid physical verification & interview -> 200
        ok = self.client.post(
            "/api/continuity/verifications/approve",
            headers=admin_h,
            json={
                "entity_type": "pharmacy",
                "entity_id": "PH900",
                "display_name": "HealthPlus Pharmacy",
                "credentials_ref": "DL-MH-2026-900",
                "interview_notes": "In-person inspection passed; license verified.",
            },
        )
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()["status"], "approved")

        # Deactivate works
        deact = self.client.post(
            "/api/continuity/verifications/deactivate",
            headers=admin_h,
            json={"entity_type": "pharmacy", "entity_id": "PH900"},
        )
        self.assertEqual(deact.status_code, 200)
        self.assertEqual(deact.json()["status"], "deactivated")

    def test_rx_pharmacy_consent_approve_and_deny(self) -> None:
        doc_h = self._login("mediconnect.doctor7@gmail.com", "Doctor@123")
        pat_h = self._login("furatixxx@gmail.com", "Patient@123")
        ph_h = self._login("mediconnect.pharma07@gmail.com", "Pharma@123")

        # 1. Doctor creates consent request for RX-TEST-1 (patient will APPROVE)
        r1 = self.client.post(
            "/api/continuity/consent/request",
            headers=doc_h,
            json={
                "rx_id": "RX-TEST-1",
                "patient_id": "P001",
                "doctor_id": "D001",
                "medicines_summary": "Metformin 500mg BD x 30 days",
            },
        )
        self.assertEqual(r1.status_code, 200, r1.text)
        tok1 = r1.json()["token"]

        # Pharmacist MUST NOT see unapproved Rx
        ph_before = self.client.get("/api/continuity/consent", headers=ph_h).json()["items"]
        self.assertFalse(any(x["rx_id"] == "RX-TEST-1" for x in ph_before))

        # Patient APPROVES
        app_resp = self.client.post(
            "/api/continuity/consent/RX-TEST-1/respond",
            headers=pat_h,
            json={"decision": "approve", "token": tok1},
        )
        self.assertEqual(app_resp.status_code, 200, app_resp.text)
        self.assertEqual(app_resp.json()["decision"], "approved")
        self.assertTrue(app_resp.json()["matched_pharmacy_id"])

        # Pharmacist NOW sees it and updates status to Delivered
        ph_after = self.client.get("/api/continuity/consent", headers=ph_h).json()["items"]
        self.assertTrue(any(x["rx_id"] == "RX-TEST-1" for x in ph_after))
        upd = self.client.post(
            "/api/continuity/consent/RX-TEST-1/order-status",
            headers=ph_h,
            json={"order_status": "Delivered"},
        )
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.json()["order_status"], "Delivered")

        # 2. Doctor creates RX-TEST-2 (patient will DENY)
        r2 = self.client.post(
            "/api/continuity/consent/request",
            headers=doc_h,
            json={
                "rx_id": "RX-TEST-2",
                "patient_id": "P001",
                "doctor_id": "D001",
                "medicines_summary": "Vitamin D3 60K weekly",
            },
        )
        self.assertEqual(r2.status_code, 200)
        deny_resp = self.client.post(
            "/api/continuity/consent/RX-TEST-2/respond",
            headers=pat_h,
            json={"decision": "deny"},
        )
        self.assertEqual(deny_resp.status_code, 200)
        self.assertEqual(deny_resp.json()["order_status"], "Declined")

        # Pharmacist MUST NEVER see denied Rx
        ph_denied = self.client.get("/api/continuity/consent", headers=ph_h).json()["items"]
        self.assertFalse(any(x["rx_id"] == "RX-TEST-2" for x in ph_denied))

    def test_smart_reminder_responses(self) -> None:
        pat_h = self._login("furatixxx@gmail.com", "Patient@123")
        for opt in ("Taken", "Not Taken", "Remind Me Later", "Need Help"):
            resp = self.client.post(
                "/api/continuity/reminders/respond",
                headers=pat_h,
                json={"medicine": "Metformin 500mg", "response": opt},
            )
            self.assertEqual(resp.status_code, 200, resp.text)
            self.assertEqual(resp.json()["response"], opt)

        hist = self.client.get("/api/continuity/reminders/history", headers=pat_h)
        self.assertEqual(hist.status_code, 200)
        self.assertEqual(len(hist.json()["items"]), 4)


if __name__ == "__main__":
    unittest.main()
