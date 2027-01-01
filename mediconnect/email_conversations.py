"""Persistent email threads. Additive migration; no message contents in audit events."""
from __future__ import annotations

import re
import sqlite3
import uuid

SCHEMA = """
CREATE TABLE IF NOT EXISTS email_conversations (
 conversation_id TEXT PRIMARY KEY, user_id TEXT NOT NULL DEFAULT '',
 patient_id TEXT NOT NULL DEFAULT '', recipient TEXT NOT NULL,
 workflow_type TEXT NOT NULL, workflow_id TEXT NOT NULL DEFAULT '',
 request_version TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS email_messages (
 id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT NOT NULL DEFAULT '',
 direction TEXT NOT NULL CHECK(direction IN ('inbound','outbound')),
 message_id TEXT NOT NULL UNIQUE, in_reply_to TEXT NOT NULL DEFAULT '',
 references_header TEXT NOT NULL DEFAULT '', sender TEXT NOT NULL,
 recipient TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL,
 received_at TEXT NOT NULL DEFAULT (datetime('now')),
 status TEXT NOT NULL, verification TEXT NOT NULL DEFAULT 'unverified',
 intent TEXT NOT NULL DEFAULT '', summary TEXT NOT NULL DEFAULT '',
 action_taken TEXT NOT NULL DEFAULT '', error TEXT NOT NULL DEFAULT '',
 attachments TEXT NOT NULL DEFAULT '[]', outbox_id INTEGER,
 review_note TEXT NOT NULL DEFAULT '', reviewed_by TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS email_messages_queue ON email_messages(status, id);
CREATE INDEX IF NOT EXISTS email_messages_thread ON email_messages(conversation_id, id);
"""


def init_conversation_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    cols = {r['name'] for r in conn.execute('PRAGMA table_info(email_outbox)')}
    for name, definition in {
        'message_id': "TEXT NOT NULL DEFAULT ''", 'conversation_id': "TEXT NOT NULL DEFAULT ''",
        'in_reply_to': "TEXT NOT NULL DEFAULT ''", 'references_header': "TEXT NOT NULL DEFAULT ''",
        'idempotency_key': 'TEXT', 'attempts': 'INTEGER NOT NULL DEFAULT 0',
        'attachments_json': "TEXT NOT NULL DEFAULT '[]'",
        'policy_context_json': "TEXT NOT NULL DEFAULT '{}'",
        'enforce_policy': 'INTEGER NOT NULL DEFAULT 1',
        'next_attempt_at': "TEXT NOT NULL DEFAULT ''",
        'html_body': "TEXT NOT NULL DEFAULT ''",
    }.items():
        if name not in cols:
            conn.execute(f'ALTER TABLE email_outbox ADD COLUMN {name} {definition}')
    conn.execute('CREATE UNIQUE INDEX IF NOT EXISTS email_outbox_idempotency ON email_outbox(idempotency_key)')
    conn.commit()


def registered_account(conn: sqlite3.Connection, address: str):
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='users'").fetchone():
        return None
    rows = conn.execute('SELECT * FROM users WHERE lower(email)=?', (address.lower(),)).fetchall()
    return rows[0] if len(rows) == 1 and rows[0]['status'] == 'active' else None


def create_conversation(conn, recipient, category, workflow_id='', request_version=''):
    account = registered_account(conn, recipient)
    conversation_id = 'HS-' + uuid.uuid4().hex
    patient_id = account['linked_entity_id'] if account and account['role'] == 'patient' else ''
    conn.execute(
        'INSERT INTO email_conversations (conversation_id,user_id,patient_id,recipient,workflow_type,workflow_id,request_version) '
        'VALUES (?,?,?,?,?,?,?)',
        (conversation_id, account['user_id'] if account else '', patient_id, recipient.lower(), category, workflow_id, request_version),
    )
    return conversation_id


def match_conversation(conn, in_reply_to, references, subject):
    ids = re.findall(r'<[^<>\s]+>', in_reply_to + ' ' + references)
    matches = set()
    for mid in ids[-100:]:
        for row in conn.execute("SELECT conversation_id FROM email_messages WHERE message_id=? AND conversation_id!=''", (mid,)):
            matches.add(row[0])
    # A full random identifier is also useful when clients discard reply headers.
    for token in re.findall(r'HS-[a-f0-9]{32}\b', subject):
        if conn.execute('SELECT 1 FROM email_conversations WHERE conversation_id=?', (token,)).fetchone():
            matches.add(token)
    if len(matches) != 1:
        return None
    return conn.execute('SELECT * FROM email_conversations WHERE conversation_id=?', (matches.pop(),)).fetchone()
