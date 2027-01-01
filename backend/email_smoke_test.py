"""Opt-in Gmail round-trip test using a NEW, isolated test database.

Never starts the general worker or reads unrelated mailbox messages.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import secrets
import sqlite3
from pathlib import Path

from .config import DB_PATH, load_dotenv
from .schema import init_platform_db
from .routers.continuity import ensure_continuity_tables
from mediconnect.email_policy import EMAIL_RE
from mediconnect.inbox import poll_and_reply_inbox, recover_acknowledgements
from mediconnect.llm import LocalLLMClient
from mediconnect.notifications import retry_pending_emails, send_email


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['send', 'receive'])
    parser.add_argument('--db', type=Path, required=True, help='New test-only database, outside the production database.')
    parser.add_argument('--recipient', help='Test-only Gmail address (send mode).')
    args = parser.parse_args()
    if args.db.resolve() == Path(DB_PATH).resolve():
        parser.error('Use a separate test database.')
    if not os.environ.get('SMTP_HOST') or not os.environ.get('IMAP_TRUSTED_AUTHSERV_ID'):
        parser.error('Configure SMTP and IMAP_TRUSTED_AUTHSERV_ID before the live test.')
    if args.mode == 'send':
        if not args.recipient or not EMAIL_RE.fullmatch(args.recipient):
            parser.error('Provide a valid test-only recipient.')
        # Exclusive creation prevents accidentally using any existing patient DB.
        try:
            args.db.touch(exist_ok=False, mode=0o600)
        except FileExistsError:
            parser.error('Send mode requires a NEW database path.')
        conn = init_platform_db(args.db, seed_demo=False)
        ensure_continuity_tables(conn)
        conn.execute('CREATE TABLE email_smoke_meta (conversation_id TEXT NOT NULL)')
        conn.execute("INSERT INTO patients (patient_id,name,email,treating_doctor_id,location) VALUES ('EMAIL_SMOKE_PATIENT','Email test account',?,'','Test only')", (args.recipient,))
        conn.execute("INSERT INTO users (user_id,email,name,role,password_hash,linked_entity_id) VALUES ('EMAIL_SMOKE_USER',?,'Email test account','patient','login-disabled','EMAIL_SMOKE_PATIENT')", (args.recipient,))
        now = dt.datetime.now(dt.timezone.utc)
        token = secrets.token_urlsafe(24)
        conn.execute("INSERT INTO prescription_consents (rx_id,patient_id,token,expires_at,created_at) VALUES ('EMAIL_SMOKE_RX','EMAIL_SMOKE_PATIENT',?,?,?)",
                     (token,(now+dt.timedelta(hours=24)).isoformat(),now.isoformat()))
        conn.commit()
        status = send_email(conn,args.recipient,'HealSync email round-trip test',
                            'This is a test using an isolated database. No real care workflow is involved. Reply YES or NO from Gmail to test pharmacy consent recording.',
                            category='prescription_consent',workflow_id='EMAIL_SMOKE_RX',request_version=token,
                            idempotency_key='email-smoke-outgoing')
        cid = conn.execute("SELECT conversation_id FROM email_outbox WHERE idempotency_key='email-smoke-outgoing'").fetchone()[0]
        conn.execute('INSERT INTO email_smoke_meta VALUES (?)',(cid,)); conn.commit(); conn.close()
        print(f'Outgoing test: {status}. Conversation: {cid}')
        print('Reply from the test Gmail account, then run receive mode with the same --db path.')
        return 0 if status.startswith('sent_smtp') else 1
    if not args.db.is_file():
        parser.error('Test database not found. Run send mode first.')
    conn = sqlite3.connect(args.db)
    conn.row_factory = sqlite3.Row
    try:
        marker = conn.execute('SELECT conversation_id FROM email_smoke_meta').fetchone()
        if not marker or conn.execute("SELECT COUNT(*) FROM users WHERE user_id!='EMAIL_SMOKE_USER'").fetchone()[0]:
            raise ValueError('Not an isolated email test database')
        results = poll_and_reply_inbox(conn,LocalLLMClient(),conversation_id=marker[0])
        recover_acknowledgements(conn)
        retry_pending_emails(conn)
        row = conn.execute("SELECT status,verification,intent,action_taken FROM email_messages WHERE direction='inbound' ORDER BY id DESC LIMIT 1").fetchone()
        ack = conn.execute("SELECT delivery_status FROM email_outbox WHERE category='acknowledgement' ORDER BY id DESC LIMIT 1").fetchone()
        if not row:
            print('No test reply received yet. Reply from Gmail, then rerun receive mode.')
            return 1
        print('Inbound test:', dict(row))
        print('Acknowledgement:', ack[0] if ack else 'not sent')
        passed = row['verification']=='verified' and row['status']=='processed' and ack and ack[0].startswith('sent_smtp')
        print('LIVE ROUND-TRIP: ' + ('PASS' if passed else 'INCOMPLETE (review test configuration/queue)'))
        return 0 if passed else 1
    finally:
        conn.close()


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, sqlite3.Error, RuntimeError, ValueError) as exc:
        print(f'Live test failed: {type(exc).__name__}. Inspect configuration without sharing secrets.')
        raise SystemExit(1)
