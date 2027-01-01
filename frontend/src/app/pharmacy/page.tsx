"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AlertTriangle, LayoutDashboard, Loader2, Package, Pill, Plus, Trash2 } from "lucide-react";
import { AuthUser, apiFetch, getStoredUser } from "@/lib/api";
import { MetricTile, NavItem, PortalShell, StatusBadge, Toast } from "@/components/PortalShell";
import GlideSelect from "@/components/GlideSelect";

const DELIVERY_OPTIONS = [
  { value: "Pharmacy Notified", label: "Notified", tag: "Step 1" },
  { value: "Order Confirmed", label: "Confirmed", tag: "Step 2" },
  { value: "Processing", label: "Processing", tag: "Step 3" },
  { value: "Out for Delivery", label: "Out for Delivery", tag: "Step 4" },
  { value: "Delivered", label: "Delivered", tag: "Done" },
];

export default function PharmacyPortal() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [tab, setTab] = useState("overview");
  const [stock, setStock] = useState<Array<{ id: number; pharmacy_id: string; pharmacy_name: string; medicine: string; quantity: number }>>([]);
  const [orders, setOrders] = useState<Array<{ task_id: string; patient_id: string; summary: string; status: string; payload_obj?: Record<string, string> }>>([]);
  const [stats, setStats] = useState<Record<string, number>>({ total_skus: 0, low_stock_count: 0, total_orders: 0, delivered_count: 0 });
  const [newMed, setNewMed] = useState("");
  const [newQty, setNewQty] = useState("25");
  const [busyKey, setBusyKey] = useState("");
  const [toast, setToast] = useState<{ msg: string; type: "ok" | "error" }>({ msg: "", type: "ok" });

  const notify = (msg: string, type: "ok" | "error" = "ok") => setToast({ msg, type });

  const loadAll = useCallback(async () => {
    try {
      const [d, s] = await Promise.all([
        apiFetch<{ stats: Record<string, number>; orders: typeof orders }>("/api/pharmacy/dashboard"),
        apiFetch<{ items: typeof stock }>("/api/pharmacy/stock"),
      ]);
      setStats(d.stats);
      setOrders(d.orders);
      setStock(s.items);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to load pharmacy data.", "error");
    }
  }, []);

  useEffect(() => {
    const stored = getStoredUser();
    if (!stored || stored.role !== "pharmacist") {
      router.push("/login");
      return;
    }
    setUser(stored);
    loadAll();
  }, [router, loadAll]);

  if (!user) return null;

  const navItems: NavItem[] = [
    { id: "overview", label: "Overview", icon: <LayoutDashboard className="w-4 h-4" /> },
    { id: "inventory", label: "Medicine Inventory", icon: <Pill className="w-4 h-4" />, badge: stats.low_stock_count },
    { id: "orders", label: "Orders & Delivery", icon: <Package className="w-4 h-4" /> },
  ];

  async function handleAddStock(e: React.FormEvent) {
    e.preventDefault();
    if (busyKey) return;
    setBusyKey("add");
    try {
      await apiFetch("/api/pharmacy/stock", { method: "POST", body: JSON.stringify({ medicine: newMed, quantity: Number(newQty) }) });
      notify("Medicine added to inventory.");
      setNewMed("");
      loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to add medicine.", "error");
    } finally {
      setBusyKey("");
    }
  }

  async function handleUpdateQty(id: number, qty: number) {
    if (busyKey) return;
    setBusyKey(`qty:${id}`);
    try {
      await apiFetch(`/api/pharmacy/stock/${id}`, { method: "PATCH", body: JSON.stringify({ quantity: Math.max(0, qty) }) });
      notify("Stock updated.");
      loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to update stock.", "error");
    } finally {
      setBusyKey("");
    }
  }

  async function handleDeleteStock(id: number) {
    if (busyKey) return;
    setBusyKey(`del:${id}`);
    try {
      await apiFetch(`/api/pharmacy/stock/${id}`, { method: "DELETE" });
      notify("Medicine deleted.");
      loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to delete medicine.", "error");
    } finally {
      setBusyKey("");
    }
  }

  async function handleOrderStatus(taskId: string, status: string) {
    try {
      await apiFetch(`/api/pharmacy/orders/${taskId}/status`, { method: "PATCH", body: JSON.stringify({ status }) });
      notify(`Order ${taskId} updated to ${status}`);
      loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to update delivery status.", "error");
    }
  }

  return (
    <PortalShell user={user} portalName="Pharmacy Fulfilment" roleLabel="Pharmacist Portal" navItems={navItems} activeTab={tab} onTabChange={setTab}>
      {tab === "overview" && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <MetricTile label="Total SKUs" value={stats.total_skus} icon={<Pill className="w-4 h-4" />} />
          <MetricTile label="Low Stock Alerts" value={stats.low_stock_count} tone="danger" icon={<AlertTriangle className="w-4 h-4" />} />
          <MetricTile label="Total Orders" value={stats.total_orders} icon={<Package className="w-4 h-4" />} />
          <MetricTile label="Delivered" value={stats.delivered_count} tone="teal" />
        </div>
      )}

      {tab === "inventory" && (
        <div className="space-y-6">
          <form onSubmit={handleAddStock} className="hs-card p-5 flex flex-wrap gap-3">
            <input className="hs-input flex-1 min-w-[200px]" placeholder="Medicine name" required value={newMed} onChange={(e) => setNewMed(e.target.value)} />
            <input type="number" min={0} className="hs-input w-32" value={newQty} onChange={(e) => setNewQty(e.target.value)} />
            <button type="submit" disabled={Boolean(busyKey)} className="hs-btn-primary disabled:opacity-55 cursor-pointer">
              {busyKey === "add" ? <><Loader2 className="w-4 h-4 animate-spin" /> Adding...</> : <><Plus className="w-4 h-4" /> Add medicine</>}
            </button>
          </form>
          <div className="hs-card overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="border-b border-[var(--border)] bg-[var(--surface-muted)] text-xs uppercase text-[var(--muted)]">
                <tr>
                  <th className="p-4">Pharmacy</th>
                  <th className="p-4">Medicine</th>
                  <th className="p-4">Quantity</th>
                  <th className="p-4">Status</th>
                  <th className="p-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {stock.map((s) => (
                  <tr key={s.id} className="border-b border-[var(--border)] hover:bg-[var(--surface-muted)]/35 transition-colors">
                    <td className="p-4 text-xs text-[var(--muted)]">{s.pharmacy_name}</td>
                    <td className="p-4 font-medium text-[var(--ink)]">{s.medicine}</td>
                    <td className="p-4 font-mono text-[var(--ink)]">{s.quantity}</td>
                    <td className="p-4"><StatusBadge status={s.quantity === 0 ? "out of stock" : s.quantity <= 5 ? "low stock" : "active"} /></td>
                    <td className="p-4 text-right space-x-2">
                      <button type="button" disabled={Boolean(busyKey)} onClick={() => handleUpdateQty(s.id, s.quantity + 10)} className="hs-btn-ghost text-xs py-1 px-2 disabled:opacity-45 cursor-pointer">+10</button>
                      <button type="button" disabled={Boolean(busyKey)} onClick={() => handleUpdateQty(s.id, s.quantity - 1)} className="hs-btn-ghost text-xs py-1 px-2 disabled:opacity-45 cursor-pointer">-1</button>
                      <button type="button" disabled={Boolean(busyKey)} onClick={() => handleDeleteStock(s.id)} className="text-[#c73e3a] hover:opacity-75 disabled:opacity-40 transition-opacity cursor-pointer" aria-label={`Delete ${s.medicine}`}>
                        {busyKey === `del:${s.id}` ? <Loader2 className="w-4 h-4 inline animate-spin" /> : <Trash2 className="w-4 h-4 inline" />}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "orders" && (
        <div className="hs-card p-6 space-y-4">
          <h2 className="text-base font-semibold text-[var(--ink)]">Prescription Order Queue</h2>
          {orders.length === 0 ? (
            <p className="text-sm text-[var(--muted)]">No pharmacy orders yet.</p>
          ) : (
            orders.map((o) => (
              <div key={o.task_id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-lg border border-[var(--border)] bg-[var(--surface-muted)]/35 p-4">
                <div>
                  <div className="text-sm font-semibold">{o.summary}</div>
                  <div className="text-xs font-mono text-[#475569]">{o.task_id} • Patient: {o.patient_id}</div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={o.payload_obj?.delivery_status || o.status} />
                  <div className="w-48">
                    <GlideSelect
                      options={DELIVERY_OPTIONS}
                      value={o.payload_obj?.delivery_status || "Order Confirmed"}
                      onChange={(val) => handleOrderStatus(o.task_id, val)}
                      ariaLabel={`Delivery status for ${o.task_id}`}
                      size="sm"
                      menuWidth={224}
                      align="right"
                      showTags
                    />
                  </div>
                </div>
              </div>
            ))
          )}
        </div>
      )}

      <Toast message={toast.msg} type={toast.type} onClose={() => setToast({ msg: "", type: "ok" })} />
    </PortalShell>
  );
}
