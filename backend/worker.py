"""Managed single-instance background worker for reminders, inbox auto-reply, and self-healing."""

from __future__ import annotations

import argparse
import os
import time

from mediconnect.healing import run_healing_cycle
from mediconnect.inbox import poll_and_reply_inbox
from mediconnect.llm import LocalLLMClient
from mediconnect.notifications import send_due_reminders, retry_pending_emails
from mediconnect.inbox import recover_acknowledgements

from .config import DB_PATH, load_dotenv
from .schema import init_platform_db


def main() -> int:
    load_dotenv()
    parser = argparse.ArgumentParser(description="HealSync AI background worker")
    parser.add_argument("--interval", type=int, default=60, help="Seconds between worker cycles.")
    parser.add_argument("--once", action="store_true", help="Run a single cycle and exit.")
    parser.add_argument("--enable-inbox", action="store_true", help="Enable IMAP inbox auto-reply polling.")
    parser.add_argument("--enable-heal", action="store_true", help="Enable self-healing cycle.")
    args = parser.parse_args()

    print(f"[worker] Started (interval={args.interval}s, db={DB_PATH})")
    while True:
        conn = init_platform_db(DB_PATH, seed_demo=True)
        try:
            sent = send_due_reminders(conn)
            if sent:
                print(f"[worker] Dispatched/logged {len(sent)} due reminder(s)")

            recover_acknowledgements(conn)
            retry_pending_emails(conn)

            if args.enable_inbox:
                try:
                    replied = poll_and_reply_inbox(conn, LocalLLMClient())
                    if replied:
                        print(f"[worker] Recorded {len(replied)} inbound email(s)")
                except Exception as exc:
                    print(f"[worker] Inbox polling failed: {type(exc).__name__}; retry next cycle")

            retry_pending_emails(conn)

            if args.enable_heal:
                try:
                    res = run_healing_cycle(conn, LocalLLMClient(), approval_callback=lambda *_: False)
                    if res:
                        print(f"[worker] Healing cycle: {res}")
                except Exception as exc:
                    print(f"[worker] Healing cycle skipped: {exc}")
        finally:
            conn.close()

        if args.once:
            break
        time.sleep(args.interval)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
