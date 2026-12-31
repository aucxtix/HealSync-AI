import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from mediconnect.agents import build_medi_connect_agent
from mediconnect.db import init_db
from mediconnect.healing import break_something, guard_decision, run_healing_cycle
from mediconnect.llm import LocalLLMClient
from mediconnect.rules import (
    approve_task,
    check_emergency,
    format_outcomes_reply,
    submit_doctor_order,
    validate_proposals,
)


class MockLLMServer:
    """Thread-safe mock OpenAI-compatible /v1/chat/completions server."""

    def __init__(self, responder):
        self.responder = responder
        self.requests: list[dict] = []

        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args) -> None:  # noqa: A002
                return

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                outer.requests.append(body)
                payload = outer.responder(body, len(outer.requests))
                raw = json.dumps(payload).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *args):
        self.server.shutdown()
        self.server.server_close()

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_address[1]}/v1"


class TestMediConnect(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test.db"
        self.conn = init_db(self.db_path, seed=True)

    def tearDown(self) -> None:
        self.conn.close()
        self.tmp.cleanup()

    def test_emergency_triage_blocks_ai_and_logs(self) -> None:
        reply = check_emergency(self.conn, "sess_1", "I have severe chest pain right now")
        self.assertIsNotNone(reply)
        self.assertIn("112", reply)
        row = self.conn.execute(
            "SELECT * FROM audit_log WHERE action = 'emergency_detected'"
        ).fetchone()
        self.assertIsNotNone(row)
        self.assertEqual(row["actor"], "sess_1")

        self.assertIsNone(check_emergency(self.conn, "sess_1", "I want to book a checkup"))

    def test_doctor_order_enforces_treating_doctor(self) -> None:
        ok, msg = submit_doctor_order(
            self.conn, doctor_id="D002", patient_id="P001", order_type="prescription", item="Aspirin"
        )
        self.assertFalse(ok)
        self.assertIn("Rejected", msg)
        rej = self.conn.execute(
            "SELECT * FROM audit_log WHERE action = 'doctor_order_rejected'"
        ).fetchone()
        self.assertIsNotNone(rej)

        ok2, msg2 = submit_doctor_order(
            self.conn, doctor_id="D001", patient_id="P001", order_type="prescription", item="Aspirin"
        )
        self.assertTrue(ok2)
        self.assertIn("Recorded", msg2)

    def test_master_subagent_proposal_validation_and_approval(self) -> None:
        def responder(body: dict, call_num: int) -> dict:
            sys_msg = body["messages"][0]["content"]
            last_role = body["messages"][-1]["role"]

            # Master Agent turn
            if "HealSync AI" in sys_msg:
                if last_role == "user":
                    return {
                        "choices": [
                            {
                                "message": {
                                    "role": "assistant",
                                    "content": None,
                                    "tool_calls": [
                                        {
                                            "id": "m1",
                                            "type": "function",
                                            "function": {
                                                "name": "doctor_agent",
                                                "arguments": json.dumps(
                                                    {
                                                        "request": "patient_id=P001 session_id=s_book book slot S001"
                                                    }
                                                ),
                                            },
                                        }
                                    ],
                                }
                            }
                        ]
                    }
                return {
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": "I have proposed booking slot S001. Please approve it.",
                            }
                        }
                    ]
                }

            # Doctor Agent turn
            if "Doctor Agent" in sys_msg:
                if last_role == "user":
                    return {
                        "choices": [
                            {
                                "message": {
                                    "role": "assistant",
                                    "content": None,
                                    "tool_calls": [
                                        {
                                            "id": "d1",
                                            "type": "function",
                                            "function": {
                                                "name": "propose_booking",
                                                "arguments": json.dumps(
                                                    {
                                                        "session_id": "s_book",
                                                        "patient_id": "P001",
                                                        "slot_id": "S001",
                                                        "summary": "Appointment with Dr. Asha Mehta on 2026-12-31 10:00",
                                                    }
                                                ),
                                            },
                                        }
                                    ],
                                }
                            }
                        ]
                    }
                return {
                    "choices": [
                        {
                            "message": {
                                "role": "assistant",
                                "content": "Proposed booking for S001.",
                            }
                        }
                    ]
                }

            raise AssertionError(f"Unexpected agent call: {sys_msg}")

        with MockLLMServer(responder) as srv:
            llm = LocalLLMClient(base_url=srv.base_url, model="mock-model")
            master = build_medi_connect_agent(self.conn, llm)
            reply = master.run("Session ID: s_book\nPatient message: Book S001 for P001")
            outcomes = validate_proposals(self.conn, "s_book")
            full = format_outcomes_reply(reply, outcomes)

            self.assertEqual(len(outcomes), 1)
            self.assertTrue(outcomes[0].valid)
            self.assertIn("Awaiting your approval", full)

            # Approve and verify slot S001 is now booked
            res = approve_task(self.conn, outcomes[0].task_id)
            self.assertIn("Confirmed", res)
            slot = self.conn.execute("SELECT is_booked FROM slots WHERE slot_id = 'S001'").fetchone()
            self.assertEqual(slot["is_booked"], 1)

            # Duplicate booking proposal for same slot must be rejected
            self.conn.execute(
                "INSERT INTO tasks (task_id, session_id, patient_id, type, status, summary, payload) "
                "VALUES ('T_DUP', 's_book_2', 'P001', 'booking', 'proposed', 'Dup', '{\"slot_id\":\"S001\"}')"
            )
            self.conn.commit()
            dup_outcomes = validate_proposals(self.conn, "s_book_2")
            self.assertFalse(dup_outcomes[0].valid)
            self.assertEqual(dup_outcomes[0].reason, "Slot is already booked.")

    def test_self_healing_cycle_and_guard(self) -> None:
        # Guard falls back to alert_admin if AI returns disallowed action
        guarded = guard_decision(
            {"action": "prescribe_drug", "reason": "bad"},
            {
                "allowed": ["reorder_other_pharmacy", "alert_admin"],
                "patient_email": "p@example.com",
                "doctor_email": "d@example.com",
                "admin_email": "a@example.com",
                "item": "Amoxicillin 250mg",
                "other_pharmacy": "PH002",
                "patient_id": "P001",
                "sub_name": "",
                "summary": "Demo",
            },
        )
        self.assertEqual(guarded["action"], "alert_admin")

        # Inject out_of_stock failure and heal with mock LLM + approval
        task_id = break_something(self.conn, failure="out_of_stock", patient_id="P001", medicine="Amoxicillin 250mg")

        def responder(body: dict, call_num: int) -> dict:
            return {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": json.dumps(
                                {
                                    "action": "reorder_other_pharmacy",
                                    "reason": "HealthPlus Pharmacy has Amoxicillin 250mg in stock.",
                                }
                            ),
                        }
                    }
                ]
            }

        with MockLLMServer(responder) as srv:
            llm = LocalLLMClient(base_url=srv.base_url, model="mock-model")
            res = run_healing_cycle(self.conn, llm, approval_callback=lambda *_: True)
            self.assertIsNotNone(res)
            self.assertEqual(res["task_id"], task_id)
            self.assertEqual(res["status"], "done")
            self.assertEqual(res["action"], "reorder_other_pharmacy")

            stock = self.conn.execute(
                "SELECT quantity FROM stock WHERE pharmacy_id = 'PH002' AND medicine = 'Amoxicillin 250mg'"
            ).fetchone()
            self.assertEqual(stock["quantity"], 9)


    def test_email_reminders_appointments_medicines_opds(self) -> None:
        from mediconnect.notifications import send_due_reminders
        from mediconnect.rules import update_delivery_status

        # 1. Book & approve OPD slot S002 -> creates opd_reminder + confirmation email
        self.conn.execute(
            "INSERT INTO tasks (task_id, session_id, patient_id, type, status, summary, payload) "
            "VALUES ('T_OPD', 's_opd', 'P001', 'booking', 'awaiting_approval', 'OPD with Dr. Asha Mehta', '{\"slot_id\":\"S002\"}')"
        )
        self.conn.commit()
        res_opd = approve_task(self.conn, "T_OPD")
        self.assertIn("OPD scheduled", res_opd)

        # 2. Book & approve Teleconsultation slot S001 -> creates appointment_reminder + Meet link
        self.conn.execute(
            "INSERT INTO tasks (task_id, session_id, patient_id, type, status, summary, payload) "
            "VALUES ('T_APT', 's_apt', 'P001', 'booking', 'awaiting_approval', 'Teleconsult with Dr. Asha Mehta', '{\"slot_id\":\"S001\"}')"
        )
        self.conn.commit()
        res_apt = approve_task(self.conn, "T_APT")
        self.assertIn("https://meet.google.com/heal-s001", res_apt)

        # 3. Approve pharmacy order & mark Delivered -> creates due medicine_reminder
        self.conn.execute(
            "INSERT INTO tasks (task_id, session_id, patient_id, type, status, summary, payload) "
            "VALUES ('T_PHARM', 's_ph', 'P001', 'pharmacy_order', 'awaiting_approval', 'Order Paracetamol', "
            "'{\"prescription_task_id\":\"T_PRESC_1\",\"pharmacy_id\":\"PH001\"}')"
        )
        self.conn.commit()
        approve_task(self.conn, "T_PHARM")
        update_delivery_status(self.conn, "T_PHARM", "Delivered")

        # Force OPD & appointment reminders due now and dispatch all 3 via email
        self.conn.execute(
            "UPDATE tasks SET deadline = '2020-01-01T00:00:00+00:00' WHERE type IN ('opd_reminder', 'appointment_reminder')"
        )
        self.conn.commit()
        sent = send_due_reminders(self.conn)
        kinds = {s["kind"] for s in sent}
        self.assertEqual(kinds, {"opd", "appointment", "medicine"})

        outbox_count = self.conn.execute("SELECT COUNT(*) FROM email_outbox").fetchone()[0]
        self.assertGreaterEqual(outbox_count, 6)

    def test_adherence_voice_escalation_checkin_and_social_impact(self) -> None:
        from mediconnect.adherence import record_adherence_response, submit_recovery_checkin
        from mediconnect.rules import get_impact_metrics, sponsor_delivery

        r1 = record_adherence_response(self.conn, "P001", "Paracetamol 500mg", "NO", "Busy")
        self.assertFalse(r1["voice_escalation_triggered"])
        r2 = record_adherence_response(self.conn, "P001", "Paracetamol 500mg", "IGNORE")
        self.assertTrue(r2["voice_escalation_triggered"])

        chk = submit_recovery_checkin(
            self.conn, "P001", "I am better than yesterday, but I still have mild fever."
        )
        self.assertEqual(chk["trend"], "Improving")
        self.assertFalse(chk["emergency_escalated"])

        sponsor_msg = sponsor_delivery(self.conn, "P001", 75.0, "P002")
        self.assertIn("75.00", sponsor_msg)
        metrics = get_impact_metrics(self.conn)
        self.assertEqual(metrics["deliveries_sponsored"], 1)
        self.assertEqual(metrics["delivery_charges_supported"], 75.0)

    def test_role_emails_and_inbound_auto_reply(self) -> None:
        from mediconnect.inbox import process_inbound_email
        from mediconnect.rules import update_delivery_status

        # 1. Doctor order sends automated email from doctor role
        ok, _ = submit_doctor_order(
            self.conn, doctor_id="D001", patient_id="P001", order_type="prescription", item="Paracetamol 500mg"
        )
        self.assertTrue(ok)
        doc_mail = self.conn.execute(
            "SELECT * FROM email_outbox WHERE sender_role = 'doctor' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        self.assertIsNotNone(doc_mail)
        self.assertEqual(doc_mail["sender_email"], "mediconnect.doctor7@gmail.com")
        self.assertEqual(doc_mail["recipient"], "furatixxx@gmail.com")

        # 2. Pharmacy approval & delivery sends pharmacy role email + pharmacy dispatch to mediconnect.pharmacy.2012@gmail.com
        self.conn.execute(
            "INSERT INTO tasks (task_id, session_id, patient_id, type, status, summary, payload) "
            "VALUES ('T_PH2', 's_ph2', 'P001', 'pharmacy_order', 'awaiting_approval', 'Order Paracetamol', "
            "'{\"prescription_task_id\":\"T_PRESC_1\",\"pharmacy_id\":\"PH001\"}')"
        )
        self.conn.commit()
        approve_task(self.conn, "T_PH2")
        update_delivery_status(self.conn, "T_PH2", "Out for Delivery")

        pharm_mail = self.conn.execute(
            "SELECT * FROM email_outbox WHERE sender_role = 'pharmacy' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        self.assertIsNotNone(pharm_mail)
        self.assertIn(pharm_mail["sender_email"], {"mediconnect.pharmacy.2012@gmail.com", "mediconnect.pharma07@gmail.com"})

        dispatch_mail = self.conn.execute(
            "SELECT * FROM email_outbox WHERE category = 'pharmacy_dispatch' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        self.assertIsNotNone(dispatch_mail)
        self.assertIn(dispatch_mail["recipient"], {"mediconnect.pharmacy.2012@gmail.com", "mediconnect.pharma07@gmail.com"})

        # 3. Inbound patient email auto-reply (normal query + emergency query)
        def responder(body: dict, call_num: int) -> dict:
            return {
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "Your CBC report L001 is lab-verified and ready to share.",
                        }
                    }
                ]
            }

        with MockLLMServer(responder) as srv:
            llm = LocalLLMClient(base_url=srv.base_url, model="mock-model")
            res = process_inbound_email(
                self.conn,
                llm,
                sender_email="furatixxx@gmail.com",
                subject="Need my lab report status",
                body="Can you check my CBC report?",
                message_id="<msg-1@example.com>",
            )
            self.assertEqual(res["patient_id"], "P001")
            self.assertEqual(res["subject"], "Re: Need my lab report status")
            self.assertIn("lab-verified", res["reply"])

            em_res = process_inbound_email(
                self.conn,
                llm,
                sender_email="furatixxx@gmail.com",
                subject="Help",
                body="I have severe chest pain",
            )
            self.assertIn("112", em_res["reply"])

            # Order-related inbound email must reply via pharmacy role, not system
            ord_res = process_inbound_email(
                self.conn,
                llm,
                sender_email="furatixxx@gmail.com",
                subject="Medicine order status",
                body="When will my Paracetamol order be delivered?",
            )
            self.assertEqual(ord_res["subject"], "Re: Medicine order status")
            last_mail = self.conn.execute(
                "SELECT * FROM email_outbox ORDER BY id DESC LIMIT 1"
            ).fetchone()
            self.assertEqual(last_mail["sender_role"], "pharmacy")
            self.assertEqual(last_mail["category"], "pharmacy_order_reply")

    def test_sarvam_voice_demo_creates_wav(self) -> None:
        from mediconnect.voice import run_sarvam_voice_demo

        res = run_sarvam_voice_demo(
            self.conn, "P001", "Paracetamol 500mg", output_dir=Path(self.tmp.name) / "voice"
        )
        self.assertTrue(Path(res["audio_file"]).is_file())
        self.assertTrue(Path(res["transcript_file"]).is_file())
        self.assertGreater(Path(res["audio_file"]).stat().st_size, 100)


if __name__ == "__main__":
    unittest.main()
