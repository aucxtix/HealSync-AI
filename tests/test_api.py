"""Integration tests for FastAPI backend, authentication, RBAC, CRUD, and healthcare workflows."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend import config as cfg
from backend import auth as auth_mod
from backend.app import app
from backend.schema import init_platform_db


class TestHealSyncAPI(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "api_test.db"
        self.upload_dir = Path(self.tmp.name) / "uploads"
        cfg.DB_PATH = self.db_path
        auth_mod.DB_PATH = self.db_path
        cfg.UPLOAD_DIR = self.upload_dir
        os.environ["SMTP_HOST"] = ""
        conn = init_platform_db(self.db_path, seed_demo=True)
        conn.close()
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _login(self, email: str, password: str) -> dict[str, str]:
        resp = self.client.post("/api/auth/login", json={"email": email, "password": password})
        self.assertEqual(resp.status_code, 200, resp.text)
        token = resp.json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    def test_health_and_auth_flow(self) -> None:
        h = self.client.get("/api/health")
        self.assertEqual(h.status_code, 200)
        self.assertIn("integrations", h.json())

        # Invalid login rejected
        bad = self.client.post("/api/auth/login", json={"email": "furatixxx@gmail.com", "password": "wrong"})
        self.assertEqual(bad.status_code, 401)

        # Register new patient
        reg = self.client.post(
            "/api/auth/register",
            json={
                "name": "Test Patient",
                "email": "newpat@healsync.test",
                "password": "StrongPassword!1",
                "location": "Pune",
                "language": "English",
            },
        )
        self.assertEqual(reg.status_code, 201, reg.text)
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        me = self.client.get("/api/auth/me", headers=headers)
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["role"], "patient")

        # Logout revokes token
        lo = self.client.post("/api/auth/logout", headers=headers)
        self.assertEqual(lo.status_code, 200)
        after = self.client.get("/api/auth/me", headers=headers)
        self.assertEqual(after.status_code, 401)

    def test_rbac_enforcement(self) -> None:
        pat_h = self._login("furatixxx@gmail.com", "Patient@123")
        doc_h = self._login("mediconnect.doctor7@gmail.com", "Doctor@123")
        pharm_h = self._login("mediconnect.pharma07@gmail.com", "Pharma@123")
        tech_h = self._login("mediconnect.labtech@gmail.com", "LabTech@123")
        admin_h = self._login("mediconnect.system.agent@gmail.com", "Admin@123")

        # Patient cannot access admin overview or doctor portal
        self.assertEqual(self.client.get("/api/admin/overview", headers=pat_h).status_code, 403)
        self.assertEqual(self.client.get("/api/doctor/dashboard", headers=pat_h).status_code, 403)

        # Pharmacist cannot issue prescriptions
        self.assertEqual(
            self.client.post(
                "/api/doctor/prescriptions",
                headers=pharm_h,
                json={"patient_id": "P001", "item": "Amoxicillin", "quantity": 1},
            ).status_code,
            403,
        )

        # Doctor D001 cannot view P002 (assigned to D002)
        self.assertEqual(self.client.get("/api/doctor/patients/P002", headers=doc_h).status_code, 403)
        self.assertEqual(self.client.get("/api/doctor/patients/P001", headers=doc_h).status_code, 200)

        # Lab tech cannot access unrelated patient reports
        self.assertEqual(self.client.get("/api/reports?patient_id=P002", headers=tech_h).status_code, 403)

        # Admin cannot suspend the last active super-admin
        susp = self.client.patch("/api/admin/users/USR_ADMIN_1", headers=admin_h, json={"status": "suspended"})
        self.assertEqual(susp.status_code, 400)

        # Bot key cannot access admin endpoints
        bot_h = {"X-Bot-Key": cfg.BOT_API_KEY}
        self.assertEqual(self.client.get("/api/admin/overview", headers=bot_h).status_code, 403)

    def test_end_to_end_healthcare_workflows(self) -> None:
        pat_h = self._login("furatixxx@gmail.com", "Patient@123")
        doc_h = self._login("mediconnect.doctor7@gmail.com", "Doctor@123")
        pharm_h = self._login("mediconnect.pharma07@gmail.com", "Pharma@123")
        admin_h = self._login("mediconnect.system.agent@gmail.com", "Admin@123")

        # 1. Doctor matching + book slot S001 + approve
        m = self.client.get("/api/doctors/match?specialty=General&location=Mumbai", headers=pat_h)
        self.assertEqual(m.status_code, 200)
        self.assertEqual(m.json()["items"][0]["doctor_id"], "D001")

        b = self.client.post("/api/appointments/book", headers=pat_h, json={"slot_id": "S001"})
        self.assertEqual(b.status_code, 200, b.text)
        ap = self.client.post(f"/api/appointments/{b.json()['task_id']}/approve", headers=pat_h)
        self.assertEqual(ap.status_code, 200, ap.text)
        self.assertIn("meet.google.com", ap.json()["message"])

        # Duplicate booking rejected
        dup = self.client.post("/api/appointments/book", headers=pat_h, json={"slot_id": "S001"})
        self.assertEqual(dup.status_code, 409)

        # 2. Doctor issues & amends prescription (version history preserved)
        rx = self.client.post(
            "/api/doctor/prescriptions",
            headers=doc_h,
            json={"patient_id": "P001", "item": "Cetirizine", "strength": "10mg", "quantity": 5},
        )
        self.assertEqual(rx.status_code, 201, rx.text)
        rx_id = rx.json()["task_id"]
        amend = self.client.post(
            f"/api/doctor/prescriptions/{rx_id}/amend",
            headers=doc_h,
            json={"item": "Cetirizine", "strength": "5mg", "quantity": 5, "change_reason": "Reduced strength"},
        )
        self.assertEqual(amend.status_code, 200)
        self.assertEqual(amend.json()["version"], 2)

        # 3. Pharmacy stock CRUD
        stk = self.client.post(
            "/api/pharmacy/stock",
            headers=pharm_h,
            json={"medicine": "Vitamin D3", "quantity": 30},
        )
        self.assertEqual(stk.status_code, 201)
        sid = stk.json()["id"]
        self.assertEqual(
            self.client.patch(f"/api/pharmacy/stock/{sid}", headers=pharm_h, json={"quantity": 25}).status_code, 200
        )
        self.assertEqual(self.client.delete(f"/api/pharmacy/stock/{sid}", headers=pharm_h).status_code, 200)

        # 4. Report upload
        up = self.client.post(
            "/api/reports/upload",
            headers=pat_h,
            data={"test_name": "Blood Sugar", "summary": "Fasting test"},
            files={"file": ("sugar.pdf", b"%PDF-1.4 demo report", "application/pdf")},
        )
        self.assertEqual(up.status_code, 201, up.text)

        # 5. Adherence + recovery check-in + emergency + sponsorship
        a1 = self.client.post("/api/adherence/respond", headers=pat_h, json={"medicine": "Paracetamol 500mg", "response": "NO"})
        self.assertEqual(a1.status_code, 200)
        chk = self.client.post("/api/recovery/checkins", headers=pat_h, json={"text": "I am better than yesterday"})
        self.assertEqual(chk.status_code, 201)
        self.assertEqual(chk.json()["trend"], "Improving")

        amb = self.client.post(
            "/api/emergency/request",
            headers=pat_h,
            json={"symptoms": "severe chest pain", "location": "Andheri West, Mumbai"},
        )
        self.assertEqual(amb.status_code, 201)
        self.assertEqual(amb.json()["dispatch_mode"], "manual_workflow")

        sp = self.client.post("/api/sponsorship/contribute", headers=pat_h, json={"amount": 150})
        self.assertEqual(sp.status_code, 201)

        # 6. Admin overview & audit export
        ov = self.client.get("/api/admin/overview", headers=admin_h)
        self.assertEqual(ov.status_code, 200)
        csv_resp = self.client.get("/api/admin/audit/export", headers=admin_h)
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn("actor,action,entity", csv_resp.text)


if __name__ == "__main__":
    unittest.main()
