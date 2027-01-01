"""Isolated test accounts only. No production DB, provider, AI or patient actions."""
import datetime as dt
import imaplib
import json
import socketserver
import threading
from email.message import EmailMessage
from unittest.mock import patch

import pytest

from backend.schema import init_platform_db
from backend.routers.continuity import ensure_continuity_tables
from mediconnect.inbox import ingest_raw_email, poll_and_reply_inbox, process_inbound_email, recover_acknowledgements
from mediconnect.notifications import send_email, retry_pending_emails


class Classifier:
    def __init__(self, intent='custom_preference'):
        self.intent = intent

    def chat(self, messages, tools=None):
        assert tools is None
        return {'choices': [{'message': {'content': json.dumps({'intent': self.intent, 'summary': 'Test instruction'})}}]}


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv('SMTP_HOST', '')
    monkeypatch.setenv('SMTP_USER', 'system@test.example')
    monkeypatch.setenv('IMAP_USER', 'system@test.example')
    monkeypatch.setenv('IMAP_PASS', 'test-only')
    monkeypatch.setenv('IMAP_TRUSTED_AUTHSERV_ID', 'mx.test.example')
    conn = init_platform_db(tmp_path / 'email.db', seed_demo=True)
    ensure_continuity_tables(conn)
    conn.execute("UPDATE users SET email='patient@test.example' WHERE role='patient' AND linked_entity_id='P001'")
    conn.execute("UPDATE patients SET email='patient@test.example' WHERE patient_id='P001'")
    now = dt.datetime.now(dt.timezone.utc)
    conn.execute("INSERT INTO prescription_consents (rx_id,patient_id,token,expires_at,created_at) VALUES ('RX-TEST','P001','test-request-version',?,?)",
                 ((now + dt.timedelta(hours=1)).isoformat(), now.isoformat()))
    conn.commit()
    yield conn
    conn.close()


def outgoing(db):
    assert send_email(db,'patient@test.example','Pharmacy choice','Reply YES or NO',category='prescription_consent',
                      workflow_id='RX-TEST',request_version='test-request-version',idempotency_key='rx:test') == 'logged_local'
    return db.execute('SELECT * FROM email_outbox ORDER BY id DESC LIMIT 1').fetchone()


def reply(out, body='Yes', mid='<reply@test.example>', sender='patient@test.example', auth=True, references=True):
    msg = EmailMessage()
    msg['From'] = sender
    msg['To'] = 'system@test.example'
    msg['Subject'] = 'Re: ' + out['subject']
    msg['Message-ID'] = mid
    if references:
        msg['In-Reply-To'] = out['message_id']
        msg['References'] = out['message_id']
    if auth:
        msg['Authentication-Results'] = 'mx.test.example; dmarc=pass header.from=test.example'
    msg.set_content(body)
    return msg


def decision(db):
    return db.execute("SELECT decision FROM prescription_consents WHERE rx_id='RX-TEST'").fetchone()[0]


def test_approval_thread_history_and_ack(db):
    out = outgoing(db)
    msg = reply(out)
    result = ingest_raw_email(db,Classifier(),msg.as_bytes())
    assert result['status'] == 'processed'
    assert decision(db) == 'approved'
    ack = db.execute("SELECT * FROM email_outbox WHERE category='acknowledgement'").fetchone()
    assert ack['delivery_status'] == 'queued'
    assert ack['in_reply_to'] == msg['Message-ID']
    assert ack['conversation_id'] == out['conversation_id']
    assert 'successfully recorded' in ack['body']
    retry_pending_emails(db)
    assert db.execute('SELECT delivery_status FROM email_outbox WHERE id=?',(ack['id'],)).fetchone()[0] == 'logged_local'
    assert db.execute('SELECT COUNT(*) FROM email_messages WHERE conversation_id=?',(out['conversation_id'],)).fetchone()[0] == 3


def test_decline(db):
    out = outgoing(db)
    assert ingest_raw_email(db,Classifier(),reply(out,'No').as_bytes())['status'] == 'processed'
    assert decision(db) == 'denied'
    assert db.execute("SELECT matched_pharmacy_id FROM prescription_consents").fetchone()[0] == ''


@pytest.mark.parametrize('sender,auth', [('unknown@evil.example',True),('patient@test.example',False),('bad-address',True)])
def test_unverified_never_changes_consent_or_acknowledges(db,sender,auth):
    out = outgoing(db)
    result = ingest_raw_email(db,Classifier(),reply(out,sender=sender,auth=auth).as_bytes())
    assert result['status'] == 'pending_review'
    assert decision(db) == 'pending'
    assert db.execute("SELECT COUNT(*) FROM email_outbox WHERE category='acknowledgement'").fetchone()[0] == 0


def test_forged_authentication_headers(db):
    out = outgoing(db)
    msg = reply(out)
    msg['Authentication-Results'] = 'mx.test.example; dmarc=fail header.from=test.example'
    ingest_raw_email(db,Classifier(),msg.as_bytes())
    assert decision(db) == 'pending'


def test_duplicate_multiple_replies_and_recovery(db):
    out = outgoing(db)
    msg = reply(out)
    ingest_raw_email(db,Classifier(),msg.as_bytes())
    assert ingest_raw_email(db,Classifier(),msg.as_bytes())['skipped']
    second = reply(out,'No',mid='<second@test.example>')
    result = ingest_raw_email(db,Classifier(),second.as_bytes())
    assert result['status'] == 'pending_review'
    assert decision(db) == 'approved'
    # Emulate interruption after workflow commit and before queue insertion.
    db.execute("DELETE FROM email_messages WHERE direction='outbound' AND outbox_id IN (SELECT id FROM email_outbox WHERE category='acknowledgement')")
    db.execute("DELETE FROM email_outbox WHERE category='acknowledgement'")
    db.commit()
    recover_acknowledgements(db)
    recover_acknowledgements(db)
    assert db.execute("SELECT COUNT(*) FROM email_outbox WHERE category='acknowledgement'").fetchone()[0] == 2


def test_missing_headers_subject_token_and_missing_id_dedupe(db):
    out = outgoing(db)
    msg = reply(out,references=False)
    del msg['Message-ID']
    assert ingest_raw_email(db,Classifier(),msg.as_bytes())['status'] == 'processed'
    assert ingest_raw_email(db,Classifier(),msg.as_bytes())['skipped']


def test_unmatched_and_conflicting_threads(db):
    out = outgoing(db)
    msg = reply(out)
    del msg['In-Reply-To']; del msg['References']; del msg['Subject']
    msg['Subject'] = 'No conversation identifiers'
    assert ingest_raw_email(db,Classifier(),msg.as_bytes())['status'] == 'unmatched'
    send_email(db,'patient@test.example','Another thread','Test')
    other = db.execute('SELECT * FROM email_outbox ORDER BY id DESC LIMIT 1').fetchone()
    msg = reply(out,mid='<conflict@test.example>')
    msg.replace_header('References',other['message_id'])
    assert ingest_raw_email(db,Classifier(),msg.as_bytes())['status'] == 'unmatched'
    assert decision(db) == 'pending'


@pytest.mark.parametrize('intent', ['custom_preference','clinical_query','clarification_required','approval'])
def test_natural_language_ai_cannot_make_patient_decisions(db,intent):
    out = outgoing(db)
    result = ingest_raw_email(db,Classifier(intent),reply(out,'Please contact me before proceeding.').as_bytes())
    assert result['status'] == 'pending_review'
    assert decision(db) == 'pending'
    ack = db.execute("SELECT body FROM email_outbox WHERE category='acknowledgement'").fetchone()[0]
    assert 'forwarded' not in ack and 'successfully' not in ack


def test_html_and_attachments_safe(db):
    out = outgoing(db)
    msg = reply(out)
    msg.set_content('<div>Please contact me</div><script>steal()</script><img src="https://tracking.invalid">',subtype='html')
    result = ingest_raw_email(db,Classifier(),msg.as_bytes())
    row = db.execute('SELECT * FROM email_messages WHERE id=?',(result['id'],)).fetchone()
    assert 'steal' not in row['body'] and '<' not in row['body'] and 'tracking' not in row['body']
    msg = reply(out,mid='<attachment@test.example>')
    msg.add_attachment(b'MZ malicious',maintype='application',subtype='x-msdownload',filename='../../evil.exe')
    result = ingest_raw_email(db,Classifier(),msg.as_bytes())
    assert result['status'] == 'pending_review'
    assert decision(db) == 'pending'
    assert 'unsafe_attachment' in db.execute('SELECT error FROM email_messages WHERE id=?',(result['id'],)).fetchone()[0]


@pytest.mark.parametrize('change', ["UPDATE prescription_consents SET expires_at='2000-01-01T00:00:00+00:00'", "UPDATE prescription_consents SET token='superseded'", "UPDATE users SET status='suspended' WHERE email='patient@test.example'"])
def test_expired_superseded_suspended(db,change):
    out = outgoing(db)
    db.execute(change); db.commit()
    assert ingest_raw_email(db,Classifier(),reply(out).as_bytes())['status'] == 'pending_review'
    assert decision(db) == 'pending'


def test_auto_replies_ignored(db):
    out = outgoing(db)
    msg = reply(out)
    msg['Auto-Submitted'] = 'auto-replied'
    assert ingest_raw_email(db,Classifier(),msg.as_bytes())['status'] == 'ignored'
    assert decision(db) == 'pending'


def test_llm_downtime_recorded(db):
    out = outgoing(db)
    with patch.object(Classifier,'chat',side_effect=OSError('provider unavailable')):
        result = ingest_raw_email(db,Classifier(),reply(out,'Use a nearby pharmacy').as_bytes())
    assert result['status'] == 'failed'
    assert decision(db) == 'pending'


def test_outgoing_wire_headers_and_idempotency(db,monkeypatch):
    monkeypatch.setenv('SMTP_HOST','smtp.test.example')
    monkeypatch.setenv('EMAIL_REPLY_TO','system@test.example')
    captured = []
    with patch('mediconnect.notifications.smtplib.SMTP') as smtp:
        smtp.return_value.__enter__.return_value.send_message.side_effect = lambda msg: captured.append(msg) or {}
        assert send_email(db,'patient@test.example','Test','Test',idempotency_key='one') == 'sent_smtp'
        assert send_email(db,'patient@test.example','Test','Test',idempotency_key='one') == 'sent_smtp'
    assert len(captured) == 1
    row = db.execute("SELECT * FROM email_outbox WHERE idempotency_key='one'").fetchone()
    assert captured[0]['Message-ID'] == row['message_id']
    assert captured[0]['Subject'] == row['subject']
    assert captured[0]['Reply-To'] == 'system@test.example'


def test_smtp_network_retries_and_uncertain_delivery(db,monkeypatch):
    monkeypatch.setenv('SMTP_HOST','smtp.test.example')
    with patch('mediconnect.notifications.smtplib.SMTP',side_effect=OSError('down')):
        assert send_email(db,'patient@test.example','Test','Test',idempotency_key='retry') == 'retry_pending'
    db.execute("UPDATE email_outbox SET next_attempt_at='' WHERE idempotency_key='retry'"); db.commit()
    with patch('mediconnect.notifications.smtplib.SMTP') as smtp:
        smtp.return_value.__enter__.return_value.send_message.return_value = {}
        assert retry_pending_emails(db) == ['sent_smtp']
    with patch('mediconnect.notifications.smtplib.SMTP') as smtp:
        smtp.return_value.__enter__.return_value.send_message.side_effect = OSError('connection lost during DATA')
        assert send_email(db,'patient@test.example','Test','Test') == 'delivery_uncertain'
    assert retry_pending_emails(db) == []


def test_imap_reception_over_real_socket(db, monkeypatch):
    """Exercise Python IMAP client parsing and actual network reception (local fixture).

    Local test transport is plaintext loopback only; production always uses TLS.
    """
    raw = reply(outgoing(db)).as_bytes()
    commands = []

    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            self.wfile.write(b'* OK local test IMAP\r\n')
            while line := self.rfile.readline():
                fields = line.strip().split()
                tag, command = fields[:2]
                commands.append(line)
                if command == b'CAPABILITY':
                    self.wfile.write(b'* CAPABILITY IMAP4rev1\r\n' + tag + b' OK done\r\n')
                elif command == b'LOGIN':
                    self.wfile.write(tag + b' OK logged in\r\n')
                elif command == b'SELECT':
                    self.wfile.write(b'* 1 EXISTS\r\n' + tag + b' OK selected\r\n')
                elif command == b'UID' and fields[2] == b'SEARCH':
                    self.wfile.write(b'* SEARCH 1\r\n' + tag + b' OK search\r\n')
                elif command == b'UID' and b'RFC822.SIZE' in line:
                    self.wfile.write(f'* 1 FETCH (RFC822.SIZE {len(raw)})\r\n'.encode() + tag + b' OK size\r\n')
                elif command == b'UID' and fields[2] == b'FETCH':
                    self.wfile.write(f'* 1 FETCH (BODY[] {{{len(raw)}}}\r\n'.encode() + raw + b')\r\n' + tag + b' OK fetched\r\n')
                elif command == b'UID' and fields[2] == b'STORE':
                    self.wfile.write(tag + b' OK stored\r\n')
                elif command == b'LOGOUT':
                    self.wfile.write(b'* BYE\r\n' + tag + b' OK logout\r\n')
                    break
                else:
                    self.wfile.write(tag + b' BAD unsupported\r\n')

    with socketserver.TCPServer(('127.0.0.1',0),Handler) as server:
        thread = threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        monkeypatch.setenv('IMAP_HOST','127.0.0.1')
        monkeypatch.setenv('IMAP_PORT',str(server.server_address[1]))
        with patch('mediconnect.inbox.imaplib.IMAP4_SSL',imaplib.IMAP4):
            results = poll_and_reply_inbox(db,Classifier())
        server.shutdown(); thread.join()
    assert results[0]['status'] == 'processed'
    assert decision(db) == 'approved'
    assert any(b'BODY.PEEK[]' in cmd for cmd in commands)
    assert any(b'STORE' in cmd for cmd in commands)


def test_imap_downtime_retries(db):
    with patch('mediconnect.inbox.imaplib.IMAP4_SSL',side_effect=OSError('offline')) as connect:
        with pytest.raises(OSError):
            poll_and_reply_inbox(db,Classifier())
        assert connect.call_count == 2


def test_nested_attachment_is_never_an_instruction(db):
    out = outgoing(db)
    msg = reply(out,body='')
    attached = EmailMessage(); attached['From'] = 'someone@test.example'; attached.set_content('Yes')
    msg.add_attachment(attached)
    result = ingest_raw_email(db,Classifier(),msg.as_bytes())
    assert result['status'] == 'pending_review'
    assert decision(db) == 'pending'


def test_oversized_body_never_acts_on_truncated_yes(db):
    out = outgoing(db)
    msg = reply(out,'Yes' + ' ' * 25000 + 'only if you contact me first')
    result = ingest_raw_email(db,Classifier(),msg.as_bytes())
    assert result['status'] == 'pending_review'
    assert decision(db) == 'pending'


def test_persisted_policy_context_rechecked(db,monkeypatch):
    monkeypatch.setenv('SMTP_HOST','smtp.test.example')
    send_email(db,'patient@test.example','Test','Test',sender_role='doctor',policy_context={'doctor_id':'D001'},defer_delivery=True)
    db.execute("UPDATE patients SET treating_doctor_id='D002' WHERE patient_id='P001'"); db.commit()
    with patch('mediconnect.notifications.smtplib.SMTP') as smtp:
        result = retry_pending_emails(db)
        assert result[0].startswith('blocked:')
        smtp.assert_not_called()


def test_admin_queue_history_and_resolution_rbac(db,monkeypatch):
    from fastapi.testclient import TestClient
    from backend.app import app
    from backend.auth import get_db
    from backend import auth as auth_mod
    from backend import config as cfg
    path = db.execute('PRAGMA database_list').fetchone()['file']
    monkeypatch.setattr(auth_mod,'DB_PATH',path)
    monkeypatch.setattr(cfg,'DB_PATH',path)
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
    out = outgoing(db)
    msg = reply(out,'Please contact me first')
    result = ingest_raw_email(db,Classifier(),msg.as_bytes())
    client = TestClient(app)
    def headers(email, password):
        response = client.post('/api/auth/login',json={'email':email,'password':password})
        assert response.status_code == 200
        return {'Authorization': 'Bearer ' + response.json()['access_token']}
    admin = headers('mediconnect.system.agent@gmail.com','Admin@123')
    patient = headers('patient@test.example','Patient@123')
    base = '/api/admin/email-governance'
    assert client.get(base+'/messages',headers=patient).status_code == 403
    client.cookies.clear()
    assert client.get(base+'/messages').status_code == 401
    messages = client.get(base+'/messages?status=pending_review',headers=admin).json()['items']
    assert messages[0]['id'] == result['id']
    history = client.get(base+'/conversations/'+out['conversation_id'],headers=admin)
    assert history.status_code == 200
    assert 'request_version' not in history.text
    assert len(history.json()['items']) == 3
    payload = {'note':'Patient will be contacted through portal','resolution':'reviewed'}
    assert client.post(base+f"/messages/{result['id']}/resolve",headers=patient,json=payload).status_code == 403
    assert client.post(base+f"/messages/{result['id']}/resolve",headers=admin,json=payload).status_code == 200
    assert decision(db) == 'pending'
    row = db.execute('SELECT * FROM email_messages WHERE id=?',(result['id'],)).fetchone()
    assert row['verification'] == 'verified' and row['reviewed_by']
    assert row['status'] == 'reviewed'


def test_imap_marks_seen_only_after_recording(db,monkeypatch):
    from unittest.mock import MagicMock
    out = outgoing(db)
    raw = reply(out).as_bytes()
    mail = MagicMock()
    mail.select.return_value = ('OK',[])
    def uid(command, *args):
        if command == 'search': return ('OK',[b'42'])
        if command == 'fetch' and args[-1] == '(RFC822.SIZE)':
            return ('OK',[f'42 (RFC822.SIZE {len(raw)})'.encode()])
        if command == 'fetch': return ('OK',[(b'42',raw)])
        if command == 'store':
            assert db.execute("SELECT 1 FROM email_messages WHERE message_id='<reply@test.example>'").fetchone()
            return ('OK',[])
    mail.uid.side_effect = uid
    with patch('mediconnect.inbox.imaplib.IMAP4_SSL') as connection:
        connection.return_value.__enter__.return_value = mail
        assert poll_and_reply_inbox(db,Classifier())[0]['status'] == 'processed'


def test_additive_migration_preserves_legacy_outbox(tmp_path):
    from mediconnect.db import init_db
    from mediconnect.email_conversations import init_conversation_schema
    path = tmp_path/'legacy.db'
    conn = init_db(path,seed=False)
    conn.execute("INSERT INTO email_outbox (recipient,subject,body,delivery_status) VALUES ('old@test.example','Original','Preserved','logged_local')")
    conn.commit()
    init_conversation_schema(conn); init_conversation_schema(conn)
    row = conn.execute('SELECT * FROM email_outbox').fetchone()
    assert row['body'] == 'Preserved' and row['message_id'] == '' and row['delivery_status'] == 'logged_local'
    conn.close()


def test_role_smtp_fallback_preserves_wire_ids(db,monkeypatch):
    import smtplib
    from unittest.mock import MagicMock
    monkeypatch.setenv('SMTP_HOST','smtp.test.example')
    monkeypatch.setenv('SMTP_USER','system@test.example')
    monkeypatch.setenv('SMTP_PASS','system-test-pass')
    monkeypatch.setenv('SMTP_FROM','system@test.example')
    monkeypatch.setenv('DOCTOR_SMTP_USER','doctor@test.example')
    monkeypatch.setenv('DOCTOR_SMTP_PASS','doctor-test-pass')
    first, fallback = MagicMock(), MagicMock()
    first.__enter__.return_value.login.side_effect = smtplib.SMTPAuthenticationError(535,b'test login failure')
    fallback.__enter__.return_value.send_message.return_value = {}
    with patch('mediconnect.notifications.smtplib.SMTP',side_effect=[first,fallback]):
        assert send_email(db,'patient@test.example','Test','Test',sender_role='doctor') == 'sent_smtp_fallback'
    msg = fallback.__enter__.return_value.send_message.call_args[0][0]
    row = db.execute('SELECT * FROM email_outbox ORDER BY id DESC LIMIT 1').fetchone()
    assert row['message_id'] == msg['Message-ID'] and row['sender_email'] == 'system@test.example'
    first.__enter__.return_value.send_message.assert_not_called()


def test_live_helper_uses_only_new_synthetic_database(tmp_path,monkeypatch):
    from backend.email_smoke_test import main
    monkeypatch.setenv('SMTP_HOST','smtp.test.example')
    monkeypatch.setenv('IMAP_TRUSTED_AUTHSERV_ID','mx.test.example')
    monkeypatch.setattr('sys.argv',['email_smoke_test','send','--db',str(tmp_path/'live-test.db'),'--recipient','test-only@test.example'])
    with patch('mediconnect.notifications.smtplib.SMTP') as smtp:
        smtp.return_value.__enter__.return_value.send_message.return_value = {}
        assert main() == 0
    import sqlite3
    conn = sqlite3.connect(tmp_path/'live-test.db')
    assert conn.execute('SELECT patient_id FROM patients').fetchall() == [('EMAIL_SMOKE_PATIENT',)]
    assert conn.execute('SELECT COUNT(*) FROM email_smoke_meta').fetchone()[0] == 1
    conn.close()
    with pytest.raises(SystemExit):
        main()  # Existing databases must never be reused for send mode.
