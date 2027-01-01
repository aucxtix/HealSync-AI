"""Admin Email Governance & Routing API (mailbox registry, permission matrix, templates, test console)."""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from mediconnect.email_policy import authorize_email_send, init_email_governance_schema
from mediconnect.email_router import classify_and_route_email
from mediconnect.email_templates import seed_email_templates

from ..auth import audit_actor, get_db, require_roles

router = APIRouter(prefix="/api/admin/email-governance", tags=["Email Governance"])


class MailboxUpdateRequest(BaseModel):
    display_name: str | None = None
    active: bool | None = None
    can_send: bool | None = None
    can_receive: bool | None = None
    self_email_policy: str | None = None


class MatrixUpdateRequest(BaseModel):
    sender_role: str
    recipient_role: str
    allowed: bool
    constraint_note: str = ""


class TemplateUpdateRequest(BaseModel):
    subject_template: str
    body_template: str


class TestPolicyRequest(BaseModel):
    sender_role: str
    recipient: str
    subject: str = ""
    body: str = ""
    emergency_reason: str = ""


@router.get("/mailboxes")
def list_mailboxes(
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    init_email_governance_schema(conn)
    rows = conn.execute("SELECT * FROM email_mailboxes ORDER BY mailbox_id").fetchall()
    return {"items": [dict(r) for r in rows]}


@router.patch("/mailboxes/{mailbox_id}")
def update_mailbox(
    mailbox_id: str,
    body: MailboxUpdateRequest,
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    init_email_governance_schema(conn)
    existing = conn.execute("SELECT * FROM email_mailboxes WHERE mailbox_id = ?", (mailbox_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Mailbox not found.")

    updates, params = [], []
    if body.display_name is not None:
        updates.append("display_name = ?")
        params.append(body.display_name.strip())
    if body.active is not None:
        updates.append("active = ?")
        params.append(1 if body.active else 0)
    if body.can_send is not None:
        updates.append("can_send = ?")
        params.append(1 if body.can_send else 0)
    if body.can_receive is not None:
        updates.append("can_receive = ?")
        params.append(1 if body.can_receive else 0)
    if body.self_email_policy is not None:
        if body.self_email_policy not in {"allowed", "restricted", "emergency_only", "blocked"}:
            raise HTTPException(status_code=400, detail="Invalid self_email_policy.")
        updates.append("self_email_policy = ?")
        params.append(body.self_email_policy)

    if updates:
        updates.append("updated_at = datetime('now')")
        params.append(mailbox_id)
        conn.execute(f"UPDATE email_mailboxes SET {', '.join(updates)} WHERE mailbox_id = ?", params)
        conn.execute(
            "INSERT INTO email_config_audit (actor, change_type, target, details) VALUES (?, 'mailbox_updated', ?, ?)",
            (user["user_id"], mailbox_id, str(body.model_dump(exclude_none=True))),
        )
        audit_actor(conn, user, "email_mailbox_updated", mailbox_id, str(body.model_dump(exclude_none=True)))
        conn.commit()
    return dict(conn.execute("SELECT * FROM email_mailboxes WHERE mailbox_id = ?", (mailbox_id,)).fetchone())


@router.get("/matrix")
def get_matrix(
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    init_email_governance_schema(conn)
    rows = conn.execute("SELECT * FROM email_permission_matrix ORDER BY sender_role, recipient_role").fetchall()
    return {"items": [dict(r) for r in rows]}


@router.put("/matrix")
def update_matrix_rule(
    body: MatrixUpdateRequest,
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    init_email_governance_schema(conn)
    if body.sender_role == "patient" and body.recipient_role == "patient" and body.allowed:
        raise HTTPException(status_code=400, detail="Policy protection: patient-to-patient email cannot be enabled.")
    conn.execute(
        "INSERT INTO email_permission_matrix (sender_role, recipient_role, allowed, constraint_note, updated_by, updated_at) "
        "VALUES (?, ?, ?, ?, ?, datetime('now')) "
        "ON CONFLICT(sender_role, recipient_role) DO UPDATE SET allowed=excluded.allowed, "
        "constraint_note=COALESCE(NULLIF(excluded.constraint_note, ''), email_permission_matrix.constraint_note), "
        "updated_by=excluded.updated_by, updated_at=datetime('now')",
        (body.sender_role, body.recipient_role, 1 if body.allowed else 0, body.constraint_note, user["user_id"]),
    )
    conn.execute(
        "INSERT INTO email_config_audit (actor, change_type, target, details) VALUES (?, 'matrix_updated', ?, ?)",
        (user["user_id"], f"{body.sender_role}->{body.recipient_role}", f"allowed={body.allowed}"),
    )
    audit_actor(conn, user, "email_matrix_updated", f"{body.sender_role}->{body.recipient_role}", f"allowed={body.allowed}")
    conn.commit()
    return dict(
        conn.execute(
            "SELECT * FROM email_permission_matrix WHERE sender_role = ? AND recipient_role = ?",
            (body.sender_role, body.recipient_role),
        ).fetchone()
    )


@router.get("/templates")
def list_templates(
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    seed_email_templates(conn)
    rows = conn.execute("SELECT * FROM email_templates ORDER BY template_key").fetchall()
    return {"items": [dict(r) for r in rows]}


@router.put("/templates/{template_key}")
def update_template(
    template_key: str,
    body: TemplateUpdateRequest,
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    seed_email_templates(conn)
    exists = conn.execute("SELECT 1 FROM email_templates WHERE template_key = ?", (template_key,)).fetchone()
    if not exists:
        raise HTTPException(status_code=404, detail="Template not found.")
    conn.execute(
        "UPDATE email_templates SET subject_template = ?, body_template = ?, updated_at = datetime('now') WHERE template_key = ?",
        (body.subject_template, body.body_template, template_key),
    )
    conn.execute(
        "INSERT INTO email_config_audit (actor, change_type, target, details) VALUES (?, 'template_updated', ?, 'Updated subject/body')",
        (user["user_id"], template_key),
    )
    audit_actor(conn, user, "email_template_updated", template_key, "Updated template")
    conn.commit()
    return dict(conn.execute("SELECT * FROM email_templates WHERE template_key = ?", (template_key,)).fetchone())


@router.post("/test-authorize")
def test_authorization_and_routing(
    body: TestPolicyRequest,
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    decision = authorize_email_send(
        conn,
        body.sender_role,
        body.recipient,
        {"emergency_reason": body.emergency_reason} if body.emergency_reason else {},
    )
    routing = classify_and_route_email(conn, body.subject, body.body) if (body.subject or body.body) else None
    return {
        "authorization": {
            "allowed": decision.allowed,
            "sender_role": decision.sender_role,
            "recipient_role": decision.recipient_role,
            "reason": decision.reason,
            "is_emergency_exception": decision.is_emergency_exception,
        },
        "routing": routing,
    }


@router.get("/history")
def governance_history(
    user: dict[str, Any] = Depends(require_roles("admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    init_email_governance_schema(conn)
    inbound = [dict(r) for r in conn.execute("SELECT * FROM email_inbound_log ORDER BY id DESC LIMIT 50").fetchall()]
    config_audit = [dict(r) for r in conn.execute("SELECT * FROM email_config_audit ORDER BY id DESC LIMIT 50").fetchall()]
    return {"inbound_log": inbound, "config_audit": config_audit}


class MessageResolution(BaseModel):
    conversation_id: str = ''
    resolution: str = 'reviewed'
    note: str


@router.get('/messages')
def received_messages(
    status: str = '', limit: int = 50, before_id: int = 0,
    user: dict[str, Any] = Depends(require_roles('admin')),
    conn: sqlite3.Connection = Depends(get_db),
):
    from mediconnect.email_conversations import init_conversation_schema
    init_conversation_schema(conn)
    clauses, args = ["direction='inbound'"], []
    if status:
        clauses.append('status=?')
        args.append(status)
    if before_id:
        clauses.append('id<?')
        args.append(before_id)
    args.append(max(1, min(limit, 100)))
    rows = conn.execute('SELECT * FROM email_messages WHERE ' + ' AND '.join(clauses) + ' ORDER BY id DESC LIMIT ?', args).fetchall()
    return {'items': [dict(row) for row in rows]}


@router.get('/conversations/{conversation_id}')
def conversation_history(
    conversation_id: str,
    user: dict[str, Any] = Depends(require_roles('admin')),
    conn: sqlite3.Connection = Depends(get_db),
):
    row = conn.execute('SELECT conversation_id,user_id,patient_id,recipient,workflow_type,workflow_id,created_at FROM email_conversations WHERE conversation_id=?', (conversation_id,)).fetchone()
    if not row:
        raise HTTPException(404, 'Conversation not found')
    history = conn.execute('SELECT * FROM email_messages WHERE conversation_id=? ORDER BY id', (conversation_id,)).fetchall()
    return {'conversation': dict(row), 'items': [dict(item) for item in history]}


@router.post('/messages/{message_id}/resolve')
def resolve_message(
    message_id: int, body: MessageResolution,
    user: dict[str, Any] = Depends(require_roles('admin')),
    conn: sqlite3.Connection = Depends(get_db),
):
    from mediconnect.email_conversations import registered_account
    if body.resolution not in {'reviewed', 'dismissed'} or not body.note.strip() or len(body.note) > 2000:
        raise HTTPException(400, 'Provide a review note and reviewed/dismissed resolution')
    row = conn.execute("SELECT * FROM email_messages WHERE id=? AND direction='inbound'", (message_id,)).fetchone()
    if not row:
        raise HTTPException(404, 'Message not found')
    cid = body.conversation_id or row['conversation_id']
    if cid:
        thread = conn.execute('SELECT * FROM email_conversations WHERE conversation_id=?', (cid,)).fetchone()
        account = registered_account(conn, row['sender'])
        if not thread or not account or thread['user_id'] != account['user_id'] or thread['recipient'] != row['sender']:
            raise HTTPException(400, 'Sender does not belong to this conversation')
    # Matching for review never upgrades verification or executes patient instructions.
    conn.execute('UPDATE email_messages SET conversation_id=?,status=?,review_note=?,reviewed_by=? WHERE id=?',
                 (cid,body.resolution,body.note.strip(),user['user_id'],message_id))
    audit_actor(conn,user,'email_review_resolved',str(message_id),f'resolution={body.resolution}; conversation={cid}')
    conn.commit()
    return {'id': message_id, 'status': body.resolution}
