# Two-way email operations

## Architecture and delivery guarantees

The existing role-based SMTP sender and IMAP receiver are retained. SMTP sends;
IMAP receives. OAuth/Gmail API or an inbound webhook would require new provider
infrastructure; neither is used here. There is no public inbound endpoint and no
webhook signature to verify. Gmail app-password support depends on account and
Workspace policy. Google recommends OAuth for clients that support it; this
implementation uses the existing app-password architecture rather than claiming
to implement OAuth. No OAuth/API scopes are requested.

Every new outgoing email records the actual wire Message-ID, subject, recipient,
conversation and workflow before SMTP delivery. All sender roles now use a
Reply-To directed at the monitored inbox. Role authentication falls back to system
SMTP only before SMTP DATA, preserving identifiers. SMTP submissions use STARTTLS
with certificate validation. IMAP uses certificate-validated TLS on port 993.

Matching uses In-Reply-To, References, or the full random HS conversation identifier
in the subject. Conflicting identifiers are unmatched. Legacy outgoing messages
have no recoverable thread identifiers; their replies need admin review. The system
does not guess ownership from a short old subject reference or sender alone.

Inbound Message-ID has a unique constraint. Missing IDs use a stable content hash
(which can conservatively collapse identical replies). SQLite immediate transactions
serialize message claims and consent decisions. Duplicate messages never rerun a
workflow. Matching and registration alone do not authenticate a sender.

Automatic consent requires all of: an active registered account; exact account,
recipient and conversation association; trusted receiver DMARC pass aligned to the
From domain; an explicit YES/NO or supported unambiguous phrase; a current,
unexpired, pending prescription consent request; and no attachment/content flags.
A renewed request invalidates the old conversation using the existing request token.
Only pending consent can transition; subsequent contradictory replies enter review.
Approved pharmacy matching follows the existing admin-verified pharmacy registry.
No order dispatch or clinical decision is executed from email. AI has no tools and
only classifies/summarizes other natural language. AI-predicted approval is reviewed,
never used as authorization. Reminders and other workflow replies enter review.

Clinical queries, preferences, conditional decisions, and attachments stay in the
admin queue. Clinical acknowledgements say recorded for review; they do not claim
that a doctor was contacted. Unverified senders receive no automated reply, preventing
backscatter or disclosure. Bulk mail, spam flags, delivery reports and auto replies
are recorded as ignored without acknowledgements.

## Provider configuration

1. Use a dedicated Gmail/Workspace test mailbox first. Enable two-step verification
   and create an app password if permitted by account policy. IMAP must be allowed
   by the Workspace administrator. Do not use your ordinary account password.
2. Set SMTP_HOST=smtp.gmail.com, SMTP_PORT=587, SMTP_USER, SMTP_PASS, SMTP_FROM.
3. Set IMAP_HOST=imap.gmail.com, IMAP_PORT=993. Set IMAP_USER/IMAP_PASS for the
   monitored mailbox, or leave them empty to use system SMTP credentials.
4. Set EMAIL_REPLY_TO to this same mailbox. Verify test replies actually arrive
   there, including notifications sent with doctor/pharmacy credentials.
5. Establish the authentication-header trust boundary before setting
   IMAP_TRUSTED_AUTHSERV_ID (commonly mx.google.com for direct Gmail delivery).
   The receiver must remove untrusted Authentication-Results claiming its own ID
   and insert its own assertion. Do not trust headers supplied by an HTTP caller,
   mailbox import, forwarding gateway or attacker. The implementation accepts
   exactly one matching receiver assertion with aligned dmarc=pass/header.from.
   Forwarded/ambiguous/absent/failed assertions require review. Leaving this setting
   empty disables automatic consent, not reception. DMARC authenticates the sender
   domain; it does not protect against a compromised registered mailbox. Use the
   authenticated patient portal for higher-assurance or disputed consent.
6. Keep existing LOCAL_LLM_* configuration for classification. Only the reply's
   stripped text (up to 8,000 characters) is sent to the existing AI provider.
   Ensure that provider is approved for the deployment's data handling requirements.

See [Google's Gmail IMAP guidance](https://support.google.com/mail/answer/7126229)
and the [Authentication-Results trust-boundary specification](https://www.rfc-editor.org/rfc/rfc8601.html#section-7).

## Database migration and local setup

Back up the existing SQLite database. Install requirements and initialize using the
existing startup path. The migration is additive and idempotent: it adds
email_conversations and email_messages, thread/delivery/idempotency/context columns
and indexes on email_outbox. Existing tables and records are preserved. Tokens are
internal and excluded from the conversation API. Do not run schema rollback by
dropping tables with conversation history. Restore a backup if rollback is required.

```bash
python -m pip install -r requirements.txt
python -c 'from backend.config import DB_PATH; from backend.schema import init_platform_db; init_platform_db(DB_PATH, seed_demo=False).close()'
uvicorn backend.app:app --port 8000
python -m backend.worker --interval 60 --enable-inbox
```

Run one worker per mailbox/database. Run it as a supervised service with restart on
failure and a persistent database volume. Restrict database, backups and .env to the
service account. SQLite is the implemented persistence backend; DATABASE_URL does
not migrate this email integration to PostgreSQL. The API and worker must use the
same HEALSYNC_DB_PATH. IMAP polls INBOX/UNSEEN in batches of 50. Use a dedicated
mailbox so another mail client does not mark replies seen before the worker.
No application process receives mail while the worker is stopped.

Outgoing statuses: queued, sending, sent_smtp, sent_smtp_fallback, retry_pending,
failed, delivery_uncertain, blocked, logged_local. logged_local never means sent.
Pre-DATA network/authentication errors retry up to five attempts, five minutes apart.
A connection loss during or after DATA may mean the provider accepted the email;
these messages are delivery_uncertain and are never automatically resent. A process
crash can leave sending; reconcile by the persisted Message-ID with the provider
before manual requeue. SMTP cannot offer exactly-once delivery. Idempotency keys
prevent intentional duplicate submissions. Acknowledgements use a durable keyed
outbox after the inbound decision commits; a recovery scan fills enqueue gaps.

## Safety, history and administration

The admin portal's Emails tab shows inbound status filters, sender verification,
matched/unmatched state, message detail, both directions of thread history, and
review controls. Authorized admins can attach an unmatched message to a conversation
only if the registered sender belongs to it, and record a review note or dismissal.
This never upgrades sender verification or runs patient instructions. Clinical
questions must be assigned/contacted through the existing clinical workflow by an
authorized care-team member. Review actions and processing results are audited.

Admin API (JWT, admin role only):

- GET /api/admin/email-governance/messages?status=pending_review&limit=50&before_id=0
- GET /api/admin/email-governance/conversations/{conversation_id}
- POST /api/admin/email-governance/messages/{id}/resolve with
  {"conversation_id":"HS-...","resolution":"reviewed","note":"Reviewed through patient portal"}

Bodies are stored as bounded plain text; HTML scripts/styles/embeds are removed and
the UI uses escaped text. Whole message limit: 5 MiB. Body storage: 20,000 characters.
Oversized bodies cannot authorize consent. Oversized messages are fetched header-only
and recorded for review. Attachments never execute, reach the AI, or get written to
disk. Only type/size/disposition metadata is retained; PDF/PNG/JPEG signatures are
checked and unsupported or over-2-MiB files are rejected. Even valid attachments
require review through an approved upload flow. Forwarded attached emails are never
interpreted as instructions. Filenames and raw authentication headers are not stored.

Deploy with a documented retention policy appropriate to your organization. There
is deliberately no automatic deletion of clinical conversation evidence. Avoid
additional raw-mail archives. Periodically purge bodies/attachment metadata under
the approved policy, preserving required audit references. Protect API access,
backups and operator logs as patient data. Review unmatched, pending_review, failed,
delivery_uncertain and crash-left sending records daily.

## Tests and live acceptance

```bash
python -m pytest tests/ -q
cd frontend && npm run build
```

Automated tests use isolated synthetic accounts/databases. The local socket test
runs a real IMAP protocol server on loopback; it substitutes plaintext loopback for
the production TLS class only inside the test. Production transport stays TLS.
Tests cover matching, references, duplicates, multiple replies, unknown/invalid
senders, forged authentication assertions, missing IDs, HTML, nested/unsupported
attachments, content limits, expired/superseded consent, suspended accounts,
classification downtime, SMTP/IMAP failures/retries, acknowledgements and admin RBAC.

A live round-trip is deliberately opt-in. Choose a Gmail address owned solely by a
tester, set the receiver trust configuration, and use a NEW test database path:

```bash
python -m backend.email_smoke_test send --db /tmp/healsync-email-test.db --recipient YOUR_TEST_ACCOUNT@gmail.com
# In Gmail, reply YES or NO to the test email.
python -m backend.email_smoke_test receive --db /tmp/healsync-email-test.db
```

The helper rejects an existing database for send mode and the configured application
database for both modes. It creates only synthetic account/consent data, sends a
marked test email, and searches IMAP only for that random conversation subject. It
does not start patient reminders or the general inbox worker. Run receive again if
the reply has not arrived. PASS requires verified reception, processed test consent
and SMTP acknowledgement. Confirm that the acknowledgement arrives in Gmail too.
Delete the test database after collecting non-sensitive acceptance evidence.

Verification at implementation time: automated socket reception and application
checks are exercised locally. A read-only live Gmail TLS login/INBOX selection was
successful. That is connectivity evidence, not live reply acceptance. The complete
Gmail reply-and-acknowledgement acceptance test remains pending a tester's message;
do not describe the production inbound integration as verified until it passes.

## Troubleshooting

- No inbound messages: confirm the worker is running, Reply-To points to IMAP_USER,
  INBOX contains an unread reply, and no other client consumes it. Test one cycle
  with --once --enable-inbox. Poll errors log exception types without provider secrets.
- IMAP login fails: check app-password/account policy, IMAP enablement, host/port,
  outbound connectivity and TLS trust. The receiver retries transient connections
  twice per cycle, then the worker retries next cycle.
- pending_review/unverified: inspect account email/status, thread ownership and
  receiver DMARC/header trust. Do not fix this by trusting arbitrary headers.
- unmatched: older emails lack persisted IDs, headers were discarded, the subject
  identifier is missing, or identifiers conflict. Associate via admin review;
  use the authenticated portal for consent.
- failed classification: check existing LLM availability/JSON output. The message
  is retained for review; patient state remains unchanged.
- SMTP retry_pending: check STARTTLS, credentials and connectivity. Five attempts
  exhaust to failed. Blocked messages require a policy/account correction.
- delivery_uncertain/sending: search the provider by stored Message-ID before
  considering manual requeue. Never rerun an inbound action to resend an ack.
- Attachments: ask the patient to use the existing secure upload flow. Email
  attachment bytes are not retained and cannot be downloaded from the admin queue.
