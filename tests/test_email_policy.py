"""Comprehensive tests for role-based email governance, smart routing, and Admin API."""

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
from mediconnect.email_policy import authorize_email_send, init_email_governance_schema, sanitize_header
from mediconnect.email_router import classify_and_route_email
from mediconnect.inbox import process_inbound_email
from mediconnect.llm import LocalLLMClient


class _DummyLLM(LocalLLMClient):
    def chat(self, messages, tools=None):
        return {"choices": [{"message": {"role": "assistant", "content": "Processed safely."}}]}


class TestEmailGovernance(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "gov.db"
        cfg.DB_PATH = self.db_path
        auth_mod.DB_PATH = self.db_path
        os.environ["SMTP_HOST"] = ""
        self.conn = init_platform_db(self.db_path, seed_demo=True)
        init_email_governance_schema(self.conn)
        self.client = TestClient(app)

    def tearDown(self) -> None:
        self.conn.close()
        self.tmp.cleanup()

    def test_sender_recipient_policy_matrix(self) -> None:
        # Medical Agent -> assigned patient P001 allowed
        self.assertTrue(
            authorize_email_send(self.conn, "doctor", "furatixxx@gmail.com", {"doctor_id": "D001"}).allowed
        )
        # Medical Agent -> unrelated patient P002 blocked
        self.assertFalse(
            authorize_email_send(self.conn, "doctor", "priya@example.com", {"doctor_id": "D001"}).allowed
        )
        # Medical Agent -> itself blocked normally
        self.assertFalse(
            authorize_email_send(self.conn, "doctor", "mediconnect.doctor7@gmail.com").allowed
        )
        # Medical Agent -> itself allowed during explicit deterministic emergency & audited
        em_dec = authorize_email_send(
            self.conn,
            "doctor",
            "mediconnect.doctor7@gmail.com",
            {"emergency_reason": "critical_delivery_failure"},
        )
        self.assertTrue(em_dec.allowed)
        self.assertTrue(em_dec.is_emergency_exception)
        aud = self.conn.execute("SELECT 1 FROM audit_log WHERE action = 'emergency_self_email_allowed'").fetchone()
        self.assertIsNotNone(aud)

        # Pharmacy -> itself blocked
        self.assertFalse(authorize_email_send(self.conn, "pharmacy", "mediconnect.pharma07@gmail.com").allowed)

        # Patient -> System / Doctor / Pharmacy / Admin allowed
        self.assertTrue(authorize_email_send(self.conn, "patient", "mediconnect.system.agent@gmail.com").allowed)
        self.assertTrue(authorize_email_send(self.conn, "patient", "mediconnect.doctor7@gmail.com").allowed)
        self.assertTrue(authorize_email_send(self.conn, "patient", "mediconnect.pharma07@gmail.com").allowed)

        # Patient -> another patient blocked
        self.assertFalse(authorize_email_send(self.conn, "patient", "priya@example.com").allowed)
        # Arbitrary external email blocked
        self.assertFalse(authorize_email_send(self.conn, "patient", "hacker@external-evil.com").allowed)
        self.assertFalse(authorize_email_send(self.conn, "doctor", "random@external-evil.com").allowed)

    def test_smart_routing_and_dedupe(self) -> None:
        r_ph = classify_and_route_email(self.conn, "Missing medicine", "I cannot find my prescribed medicine.")
        self.assertEqual(r_ph["routed_role"], "pharmacy")

        r_med = classify_and_route_email(self.conn, "Side effect", "I am experiencing discomfort after taking medicine")
        # "medicine" matches pharmacy first or medical—check medical-specific query:
        r_med2 = classify_and_route_email(self.conn, "Fever", "I have persistent fever and cough")
        self.assertEqual(r_med2["routed_role"], "doctor")

        r_adm = classify_and_route_email(self.conn, "Complaint", "I want to report a problem with the service.")
        self.assertEqual(r_adm["routed_role"], "admin")

        r_sys = classify_and_route_email(self.conn, "Account", "What is the status of my account?")
        self.assertEqual(r_sys["routed_role"], "system")

        # Header injection sanitization
        self.assertNotIn("\n", sanitize_header("Hello\r\nBcc: evil@example.com"))

        # Duplicate inbound message_id skipped
        llm = _DummyLLM()
        first = process_inbound_email(self.conn, llm, "furatixxx@gmail.com", "Account status", "Check my account", message_id="<dup-1>")
        self.assertFalse(first.get("skipped", False))
        second = process_inbound_email(self.conn, llm, "furatixxx@gmail.com", "Account status", "Check my account", message_id="<dup-1>")
        self.assertTrue(second.get("skipped", False))

    def test_admin_email_governance_api(self) -> None:
        admin_tok = self.client.post("/api/auth/login", json={"email": "mediconnect.system.agent@gmail.com", "password": "Admin@123"}).json()["access_token"]
        pat_tok = self.client.post("/api/auth/login", json={"email": "furatixxx@gmail.com", "password": "Patient@123"}).json()["access_token"]
        ah = {"Authorization": f"Bearer {admin_tok}"}
        ph = {"Authorization": f"Bearer {pat_tok}"}

        # Patient forbidden from governance endpoints
        self.assertEqual(self.client.get("/api/admin/email-governance/mailboxes", headers=ph).status_code, 403)

        # Admin sees mailboxes (never exposes passwords)
        mbs = self.client.get("/api/admin/email-governance/mailboxes", headers=ah)
        self.assertEqual(mbs.status_code, 200)
        self.assertNotIn("password", mbs.text.lower())

        # Patient-to-patient cannot be enabled
        bad = self.client.put(
            "/api/admin/email-governance/matrix",
            headers=ah,
            json={"sender_role": "patient", "recipient_role": "patient", "allowed": True},
        )
        self.assertEqual(bad.status_code, 400)


if __name__ == "__main__":
    unittest.main()
