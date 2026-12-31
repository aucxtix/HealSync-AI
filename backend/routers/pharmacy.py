"""Pharmacy portal: medicine inventory CRUD, low-stock alerts, order queue, and delivery tracking."""

from __future__ import annotations

import json
import os
import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from mediconnect.rules import DELIVERY_STATES, update_delivery_status

from ..auth import audit_actor, get_current_user, get_db, require_roles

router = APIRouter(prefix="/api/pharmacy", tags=["Pharmacy Portal"])


class StockCreateRequest(BaseModel):
    pharmacy_id: str = "PH001"
    pharmacy_name: str = "CityCare Pharmacy"
    medicine: str = Field(min_length=2, max_length=160)
    quantity: int = Field(ge=0, le=100000)


class StockUpdateRequest(BaseModel):
    medicine: str | None = None
    quantity: int | None = Field(default=None, ge=0, le=100000)


class DeliveryStatusRequest(BaseModel):
    status: str


@router.get("/dashboard")
def pharmacy_dashboard(
    user: dict[str, Any] = Depends(require_roles("pharmacist", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    stock = [dict(r) for r in conn.execute("SELECT * FROM stock ORDER BY id").fetchall()]
    low_stock = [s for s in stock if int(s["quantity"]) <= 5]
    orders = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM tasks WHERE type = 'pharmacy_order' ORDER BY id DESC LIMIT 50"
        ).fetchall()
    ]
    for o in orders:
        try:
            o["payload_obj"] = json.loads(o["payload"] or "{}")
        except Exception:
            o["payload_obj"] = {}
    return {
        "stats": {
            "total_skus": len(stock),
            "low_stock_count": len(low_stock),
            "total_orders": len(orders),
            "delivered_count": sum(1 for o in orders if o["payload_obj"].get("delivery_status") == "Delivered"),
        },
        "low_stock": low_stock,
        "orders": orders,
    }


@router.get("/stock")
def list_stock(
    search: str = Query(default=""),
    user: dict[str, Any] = Depends(get_current_user),
    conn: sqlite3.Connection = Depends(get_db),
):
    rows = conn.execute(
        "SELECT * FROM stock WHERE lower(medicine) LIKE lower(?) OR lower(pharmacy_name) LIKE lower(?) ORDER BY id",
        (f"%{search.strip()}%", f"%{search.strip()}%"),
    ).fetchall()
    return {"items": [dict(r) for r in rows]}


@router.post("/stock", status_code=201)
def create_stock(
    body: StockCreateRequest,
    user: dict[str, Any] = Depends(require_roles("pharmacist", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    ph_email = (
        os.environ.get("PHARMACY_SMTP_FROM", "").strip()
        or os.environ.get("PHARMACY_SMTP_USER", "").strip()
        or "mediconnect.pharma07@gmail.com"
    )
    cur = conn.execute(
        "INSERT INTO stock (pharmacy_id, pharmacy_name, pharmacy_email, medicine, quantity) VALUES (?, ?, ?, ?, ?)",
        (body.pharmacy_id.strip(), body.pharmacy_name.strip(), ph_email, body.medicine.strip(), body.quantity),
    )
    audit_actor(conn, user, "stock_created", str(cur.lastrowid), f"{body.medicine} qty={body.quantity}")
    conn.commit()
    return dict(conn.execute("SELECT * FROM stock WHERE id = ?", (cur.lastrowid,)).fetchone())


@router.patch("/stock/{stock_id}")
def update_stock(
    stock_id: int,
    body: StockUpdateRequest,
    user: dict[str, Any] = Depends(require_roles("pharmacist", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    existing = conn.execute("SELECT * FROM stock WHERE id = ?", (stock_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Stock item not found.")
    med = body.medicine.strip() if body.medicine is not None else existing["medicine"]
    qty = body.quantity if body.quantity is not None else existing["quantity"]
    conn.execute("UPDATE stock SET medicine = ?, quantity = ? WHERE id = ?", (med, qty, stock_id))
    audit_actor(conn, user, "stock_updated", str(stock_id), f"{med} qty={qty}")
    conn.commit()
    return dict(conn.execute("SELECT * FROM stock WHERE id = ?", (stock_id,)).fetchone())


@router.delete("/stock/{stock_id}")
def delete_stock(
    stock_id: int,
    user: dict[str, Any] = Depends(require_roles("pharmacist", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    existing = conn.execute("SELECT * FROM stock WHERE id = ?", (stock_id,)).fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Stock item not found.")
    conn.execute("DELETE FROM stock WHERE id = ?", (stock_id,))
    audit_actor(conn, user, "stock_deleted", str(stock_id), existing["medicine"])
    conn.commit()
    return {"deleted": True, "id": stock_id}


@router.get("/orders")
def list_orders(
    status_filter: str = Query(default="", alias="status"),
    user: dict[str, Any] = Depends(require_roles("pharmacist", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    if status_filter.strip():
        rows = conn.execute(
            "SELECT * FROM tasks WHERE type = 'pharmacy_order' AND status = ? ORDER BY id DESC",
            (status_filter.strip(),),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM tasks WHERE type = 'pharmacy_order' ORDER BY id DESC"
        ).fetchall()
    items = []
    for r in rows:
        d = dict(r)
        try:
            d["payload_obj"] = json.loads(d["payload"] or "{}")
        except Exception:
            d["payload_obj"] = {}
        items.append(d)
    return {"items": items, "delivery_states": DELIVERY_STATES}


@router.patch("/orders/{task_id}/status")
def set_order_status(
    task_id: str,
    body: DeliveryStatusRequest,
    user: dict[str, Any] = Depends(require_roles("pharmacist", "admin")),
    conn: sqlite3.Connection = Depends(get_db),
):
    msg = update_delivery_status(conn, task_id, body.status)
    if msg.startswith("Invalid") or msg.startswith("Pharmacy order not found"):
        raise HTTPException(status_code=400, detail=msg)
    audit_actor(conn, user, "order_status_updated", task_id, body.status)
    return {"message": msg, "task_id": task_id, "delivery_status": body.status}
