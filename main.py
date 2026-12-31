#!/usr/bin/env python3
"""Local CLI entrypoint for HealSync AI (End-to-End Continuity of Care Platform)."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
import uuid
from pathlib import Path

from mediconnect.adherence import record_adherence_response, submit_recovery_checkin
from mediconnect.agents import build_medi_connect_agent
from mediconnect.db import init_db
from mediconnect.healing import break_something, run_healing_cycle
from mediconnect.inbox import poll_and_reply_inbox
from mediconnect.llm import DEFAULT_BASE_URL, DEFAULT_MODEL, LocalLLMClient
from mediconnect.notifications import send_due_reminders, send_email
from mediconnect.voice import run_sarvam_voice_demo
from mediconnect.rules import (
    DELIVERY_STATES,
    approve_task,
    check_emergency,
    decline_task,
    format_outcomes_reply,
    get_impact_metrics,
    sponsor_delivery,
    submit_doctor_order,
    update_delivery_status,
    validate_proposals,
)


def _load_dotenv(env_path: Path = Path(".env")) -> None:
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


def _interactive_approval(approver: str, subject: str, message: str) -> bool:
    print(f"\n[Approval Request -> {approver}] {subject}")
    print(message)
    ans = input("Approve? [y/N]: ").strip().lower()
    return ans in {"y", "yes"}


def cmd_chat(args: argparse.Namespace) -> int:
    conn = init_db(args.db)
    llm = LocalLLMClient(base_url=args.base_url, model=args.model)
    master = build_medi_connect_agent(conn, llm)
    session_id = args.session_id or f"sess_{uuid.uuid4().hex[:8]}"

    print(f"HealSync AI ready (session={session_id}, model={llm.model}, db={args.db})")
    print("Type a message, or /exit to quit.\n")

    while True:
        try:
            user_input = input("patient> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not user_input:
            continue
        if user_input in {"/exit", "/quit"}:
            break

        emergency = check_emergency(conn, session_id, user_input, patient_id=args.patient_id)
        if emergency:
            print(f"agent> {emergency}\n")
            continue

        prompt = (
            f"Session ID: {session_id}\n"
            f"Current time: {dt.datetime.now().astimezone().isoformat(timespec='seconds')}\n"
            f"Patient message: {user_input}"
        )
        try:
            reply = master.run(prompt)
            outcomes = validate_proposals(conn, session_id)
            print(f"agent> {format_outcomes_reply(reply, outcomes)}\n")
        except RuntimeError as exc:
            print(f"Error: {exc}\n", file=sys.stderr)
    return 0


def cmd_doctor_order(args: argparse.Namespace) -> int:
    conn = init_db(args.db)
    ok, msg = submit_doctor_order(
        conn,
        doctor_id=args.doctor_id,
        patient_id=args.patient_id,
        order_type=args.order_type,
        item=args.item,
        quantity=args.quantity,
        notes=args.notes,
    )
    print(msg)
    return 0 if ok else 1


def cmd_approvals(args: argparse.Namespace) -> int:
    conn = init_db(args.db)
    if args.approve:
        print(approve_task(conn, args.approve))
        return 0
    if args.decline:
        print(decline_task(conn, args.decline))
        return 0

    rows = conn.execute(
        "SELECT task_id, patient_id, type, summary, deadline FROM tasks "
        "WHERE status = 'awaiting_approval' ORDER BY id"
    ).fetchall()
    if not rows:
        print("No tasks awaiting approval.")
        return 0
    for r in rows:
        print(f"{r['task_id']} | {r['patient_id']} | {r['type']} | {r['summary']}")
    return 0


def cmd_delivery(args: argparse.Namespace) -> int:
    conn = init_db(args.db)
    print(update_delivery_status(conn, args.task_id, args.status))
    return 0


def cmd_reminders(args: argparse.Namespace) -> int:
    conn = init_db(args.db)
    if args.send_due:
        sent = send_due_reminders(conn)
        if not sent:
            print("No due reminders to send.")
        else:
            for item in sent:
                print(f"Sent {item['kind']} reminder {item['task_id']} -> {item['recipient']} ({item['delivery_status']})")
        return 0

    if args.outbox:
        rows = conn.execute(
            "SELECT created_at, sender_role, sender_email, recipient, category, subject, delivery_status "
            "FROM email_outbox ORDER BY id DESC LIMIT 20"
        ).fetchall()
        for r in rows:
            print(
                f"{r['created_at']} | [{r['sender_role']}:{r['sender_email']}] -> {r['recipient']} "
                f"| {r['category']} | {r['subject']} | {r['delivery_status']}"
            )
        return 0

    rows = conn.execute(
        "SELECT task_id, patient_id, type, status, summary, deadline FROM tasks "
        "WHERE type IN ('reminder', 'appointment_reminder', 'medicine_reminder', 'opd_reminder') ORDER BY id DESC LIMIT 20"
    ).fetchall()
    if not rows:
        print("No reminders scheduled.")
        return 0
    for r in rows:
        print(f"{r['task_id']} | {r['patient_id']} | {r['type']} | {r['status']} | {r['deadline']} | {r['summary']}")
    return 0


def cmd_adherence(args: argparse.Namespace) -> int:
    conn = init_db(args.db)
    res = record_adherence_response(conn, args.patient_id, args.medicine, args.response, args.reason)
    print(json.dumps(res, indent=2))
    return 0


def cmd_checkin(args: argparse.Namespace) -> int:
    conn = init_db(args.db)
    llm = LocalLLMClient(base_url=args.base_url, model=args.model) if args.use_llm else None
    res = submit_recovery_checkin(conn, args.patient_id, args.text, llm=llm)
    print(json.dumps(res, indent=2))
    return 0


def cmd_sponsor(args: argparse.Namespace) -> int:
    conn = init_db(args.db)
    print(sponsor_delivery(conn, args.patient_id, args.amount, args.beneficiary))
    return 0


def cmd_metrics(args: argparse.Namespace) -> int:
    conn = init_db(args.db)
    print(json.dumps(get_impact_metrics(conn), indent=2))
    return 0


def cmd_heal(args: argparse.Namespace) -> int:
    conn = init_db(args.db)
    llm = LocalLLMClient(base_url=args.base_url, model=args.model)
    cb = _interactive_approval if args.interactive else (lambda *_: True) if args.auto_approve else None

    if not args.loop:
        res = run_healing_cycle(conn, llm, approval_callback=cb)
        print(res if res else "No open failures to heal.")
        return 0

    print("Starting self-healing loop (Ctrl+C to stop)...")
    while True:
        try:
            res = run_healing_cycle(conn, llm, approval_callback=cb)
            if res:
                print(f"[heal] {res}")
            time.sleep(args.interval)
        except KeyboardInterrupt:
            print()
            break
    return 0


def cmd_break(args: argparse.Namespace) -> int:
    conn = init_db(args.db)
    task_id = break_something(conn, failure=args.failure, patient_id=args.patient_id, medicine=args.medicine)
    print(f"Injected failure task: {task_id}")
    return 0


def cmd_voice_demo(args: argparse.Namespace) -> int:
    conn = init_db(args.db)
    res = run_sarvam_voice_demo(conn, args.patient_id, args.medicine)
    if args.send_email:
        patient = conn.execute("SELECT * FROM patients WHERE patient_id = ?", (args.patient_id,)).fetchone()
        if patient and patient["email"]:
            status = send_email(
                conn,
                patient["email"],
                f"🎙️ HealSync AI: Sarvam Voice Care Reminder ({args.medicine})",
                f"Hello {patient['name']},\n\n"
                f"Attached is your Sarvam AI multilingual ({res['language']}) voice reminder reference:\n\n"
                f"\"{res['script']}\"\n\n"
                "Warm regards,\n"
                "HealSync AI Care Assistant",
                category="sarvam_voice_demo",
                attachments=[res["audio_file"], res["transcript_file"]],
            )
            res["email_status"] = status
    print(json.dumps(res, indent=2))
    return 0


def cmd_inbox_reply(args: argparse.Namespace) -> int:
    conn = init_db(args.db)
    llm = LocalLLMClient(base_url=args.base_url, model=args.model)

    if not args.loop:
        replied = poll_and_reply_inbox(conn, llm)
        if not replied:
            print("No unread patient emails to reply to.")
        else:
            for item in replied:
                print(f"Replied to {item['sender']} | {item['subject']} | {item['delivery_status']}")
        return 0

    print("Polling system.agent inbox for auto-replies (Ctrl+C to stop)...")
    while True:
        try:
            replied = poll_and_reply_inbox(conn, llm)
            for item in replied:
                print(f"[inbox] Replied to {item['sender']} ({item['delivery_status']})")
            time.sleep(args.interval)
        except KeyboardInterrupt:
            print()
            break
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    conn = init_db(args.db)
    rows = conn.execute(
        "SELECT created_at, actor, action, entity, details FROM audit_log ORDER BY id DESC LIMIT 20"
    ).fetchall()
    for r in rows:
        print(f"{r['created_at']} | {r['actor']} | {r['action']} | {r['entity']} | {r['details']}")
    return 0


def main() -> int:
    _load_dotenv()
    parser = argparse.ArgumentParser(description="HealSync AI - End-to-End Continuity of Care CLI")
    parser.add_argument("--db", default="healsync.db", help="Path to SQLite database.")
    parser.add_argument(
        "--base-url",
        default=os.environ.get("LOCAL_LLM_BASE_URL", DEFAULT_BASE_URL),
        help="Local OpenAI-compatible base URL.",
    )
    parser.add_argument(
        "--model",
        default=os.environ.get("LOCAL_LLM_MODEL", DEFAULT_MODEL),
        help="Local model name (e.g. llama3.2).",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    p_chat = sub.add_parser("chat", help="Start interactive patient chat.")
    p_chat.add_argument("--session-id", default="", help="Optional session ID.")
    p_chat.add_argument("--patient-id", default="P001", help="Optional patient ID for emergency contact lookup.")
    p_chat.set_defaults(func=cmd_chat)

    p_doc = sub.add_parser("doctor-order", help="Submit a doctor prescription or test order.")
    p_doc.add_argument("--doctor-id", required=True)
    p_doc.add_argument("--patient-id", required=True)
    p_doc.add_argument("--order-type", choices=["prescription", "test_order"], required=True)
    p_doc.add_argument("--item", required=True)
    p_doc.add_argument("--quantity", type=int, default=1)
    p_doc.add_argument("--notes", default="")
    p_doc.set_defaults(func=cmd_doctor_order)

    p_app = sub.add_parser("approvals", help="List, approve, or decline pending tasks.")
    p_app.add_argument("--approve", default="", help="Task ID to approve.")
    p_app.add_argument("--decline", default="", help="Task ID to decline.")
    p_app.set_defaults(func=cmd_approvals)

    p_del = sub.add_parser("delivery", help="Update pharmacy order delivery status and notify patient.")
    p_del.add_argument("--task-id", required=True)
    p_del.add_argument("--status", choices=DELIVERY_STATES, required=True)
    p_del.set_defaults(func=cmd_delivery)

    p_rem = sub.add_parser("reminders", help="List or email due appointment, medicine, and OPD reminders.")
    p_rem.add_argument("--send-due", action="store_true", help="Send emails for all due scheduled reminders.")
    p_rem.add_argument("--outbox", action="store_true", help="View email_outbox log.")
    p_rem.set_defaults(func=cmd_reminders)

    p_adh = sub.add_parser("adherence", help="Log YES/NO/IGNORE for a medicine reminder.")
    p_adh.add_argument("--patient-id", required=True)
    p_adh.add_argument("--medicine", required=True)
    p_adh.add_argument("--response", choices=["YES", "NO", "IGNORE"], required=True)
    p_adh.add_argument("--reason", default="")
    p_adh.set_defaults(func=cmd_adherence)

    p_chk = sub.add_parser("checkin", help="Submit a patient recovery check-in.")
    p_chk.add_argument("--patient-id", required=True)
    p_chk.add_argument("--text", required=True)
    p_chk.add_argument("--use-llm", action="store_true", help="Use local LLM to structure check-in.")
    p_chk.set_defaults(func=cmd_checkin)

    p_spn = sub.add_parser("sponsor", help="Sponsor a medicine delivery for an eligible patient.")
    p_spn.add_argument("--patient-id", required=True)
    p_spn.add_argument("--amount", type=float, required=True)
    p_spn.add_argument("--beneficiary", default="")
    p_spn.set_defaults(func=cmd_sponsor)

    p_met = sub.add_parser("metrics", help="Show HealSync AI impact & adherence metrics.")
    p_met.set_defaults(func=cmd_metrics)

    p_heal = sub.add_parser("heal", help="Run the self-healing failure recovery agent.")
    p_heal.add_argument("--loop", action="store_true", help="Run continuously.")
    p_heal.add_argument("--interval", type=int, default=60, help="Seconds between cycles in --loop mode.")
    p_heal.add_argument("--interactive", action="store_true", help="Prompt in terminal for approvals.")
    p_heal.add_argument("--auto-approve", action="store_true", help="Auto-approve fixes (demo).")
    p_heal.set_defaults(func=cmd_heal)

    p_brk = sub.add_parser("break-something", help="Inject a demo failure task.")
    p_brk.add_argument(
        "--failure",
        default="out_of_stock",
        choices=["out_of_stock", "lab_cancelled", "delayed_report", "unopened_report", "missed_followup"],
    )
    p_brk.add_argument("--patient-id", default="P001")
    p_brk.add_argument("--medicine", default="Amoxicillin 250mg")
    p_brk.set_defaults(func=cmd_break)

    p_aud = sub.add_parser("audit", help="Show recent audit_log entries.")
    p_aud.set_defaults(func=cmd_audit)

    p_inb = sub.add_parser("inbox-reply", help="Poll system.agent inbox and auto-reply to patient emails.")
    p_inb.add_argument("--loop", action="store_true", help="Poll continuously.")
    p_inb.add_argument("--interval", type=int, default=30, help="Seconds between polls in --loop mode.")
    p_inb.set_defaults(func=cmd_inbox_reply)

    p_voc = sub.add_parser("voice-demo", help="Generate a Sarvam AI multilingual voice escalation demo.")
    p_voc.add_argument("--patient-id", default="P001")
    p_voc.add_argument("--medicine", default="Paracetamol 500mg")
    p_voc.add_argument("--send-email", action="store_true", help="Email the .wav audio attachment to the patient.")
    p_voc.set_defaults(func=cmd_voice_demo)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
