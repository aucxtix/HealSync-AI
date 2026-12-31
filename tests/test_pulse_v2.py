"""Tests for HealSync Pulse, Continuity Passport, Care Gap Detection, and Email Display Names."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend import auth as auth_mod
from backend import config as cfg
from backend.app import app
from backend.schema import init_platform_db
from mediconnect.notifications import _format_sender_header


class TestHealSyncV2Pulse(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "v2.db"
        cfg.DB_PATH = self.db_path
        auth_mod.DB_PATH = self.db_path
        os.environ["SMTP_HOST"] = ""
        self.conn = init_platform_db(self.db_path, seed_demo=True)
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.conn.close()
        self.tmp.cleanup()

    def _login(self, email: str, pw: str) -> dict[str, str]:
        resp = self.client.post("/api/auth/login", json={"email": email, "password": pw})
        self.assertEqual(resp.status_code, 200, resp.text)
        return {"Authorization": f"Bearer {resp.json()['access_token']}"}

    def test_pulse_alerts_and_acknowledgement(self) -> None:
        pat_h = self._login("furatixxx@gmail.com", "Patient@123")
        alerts = self.client.get("/api/pulse/alerts", headers=pat_h)
        self.assertEqual(alerts.status_code, 200)
        items = alerts.json()["items"]
        self.assertGreater(len(items), 0)
        first_id = items[0]["alert_id"]

        # Acknowledge persists and does NOT delete/resolve the underlying care gap
        ack = self.client.post(f"/api/pulse/alerts/{first_id}/acknowledge", headers=pat_h)
        self.assertEqual(ack.status_code, 200)
        self.assertTrue(ack.json()["acknowledged"])

        after = self.client.get("/api/pulse/alerts", headers=pat_h).json()["items"]
        matched = [a for a in after if a["alert_id"] == first_id][0]
        self.assertTrue(matched["acknowledged"])
        self.assertEqual(matched["status"], "open")

    def test_continuity_passport_and_rbac(self) -> None:
        pat_h = self._login("furatixxx@gmail.com", "Patient@123")
        doc_h = self._login("mediconnect.doctor7@gmail.com", "Doctor@123")

        # Patient can view own passport P001
        own = self.client.get("/api/pulse/passport/P001", headers=pat_h)
        self.assertEqual(own.status_code, 200)
        self.assertGreater(own.json()["total_events"], 0)

        # Patient cannot view another patient's passport P002
        self.assertEqual(self.client.get("/api/pulse/passport/P002", headers=pat_h).status_code, 403)
        # Doctor D001 cannot view unassigned P002
        self.assertEqual(self.client.get("/api/pulse/passport/P002", headers=doc_h).status_code, 403)
        # Doctor D001 can view assigned P001
        self.assertEqual(self.client.get("/api/pulse/passport/P001", headers=doc_h).status_code, 200)

    def test_care_gaps_and_display_names(self) -> None:
        admin_h = self._login("mediconnect.system.agent@gmail.com", "Admin@123")
        gaps = self.client.get("/api/pulse/care-gaps", headers=admin_h)
        self.assertEqual(gaps.status_code, 200)
        gap_types = {g["type"] for g in gaps.json()["items"]}
        self.assertIn("unfulfilled_prescription", gap_types)
        self.assertIn("unverified_lab_report", gap_types)

        self.assertIn("Doctor | HealSync AI", _format_sender_header("doctor", "mediconnect.doctor7@gmail.com"))
        self.assertIn("Pharmacy | HealSync AI", _format_sender_header("pharmacy", "mediconnect.pharma07@gmail.com"))
        self.assertIn("System Support | HealSync AI", _format_sender_header("system", "mediconnect.system.agent@gmail.com"))


if __name__ == "__main__":
    unittest.main()
