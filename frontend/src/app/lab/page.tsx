"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { CheckCircle2, LayoutDashboard, Microscope, Settings } from "lucide-react";
import { AuthUser, apiFetch, getStoredUser } from "@/lib/api";
import { MetricTile, NavItem, PortalShell, StatusBadge, Toast } from "@/components/PortalShell";
import GlideSelect from "@/components/GlideSelect";

const COLLECTION_OPTIONS = [
  { value: "assigned", label: "Assigned", tag: "New" },
  { value: "accepted", label: "Accepted", tag: "Confirmed" },
  { value: "sample_collected", label: "Collected", tag: "Transit" },
  { value: "processing", label: "Processing", tag: "Lab" },
  { value: "completed", label: "Completed", tag: "Done" },
  { value: "cancelled", label: "Cancelled", tag: "Closed" },
];

export default function LabPortal() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [tab, setTab] = useState("collections");
  const [collections, setCollections] = useState<Array<Record<string, string>>>([]);
  const [stats, setStats] = useState<Record<string, number>>({ assigned: 0, pending: 0, completed: 0 });
  const [area, setArea] = useState("Mumbai");
  const [available, setAvailable] = useState(true);
  const [toast, setToast] = useState<{ msg: string; type: "ok" | "error" }>({ msg: "", type: "ok" });

  const notify = (msg: string, type: "ok" | "error" = "ok") => setToast({ msg, type });

  const loadAll = useCallback(async () => {
    try {
      const d = await apiFetch<{ technician: { area: string; available: number } | null; collections: Array<Record<string, string>>; stats: Record<string, number> }>("/api/lab/dashboard");
      setCollections(d.collections);
      setStats(d.stats);
      if (d.technician) {
        setArea(d.technician.area);
        setAvailable(Boolean(d.technician.available));
      }
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to load lab portal.", "error");
    }
  }, []);

  useEffect(() => {
    const stored = getStoredUser();
    if (!stored || stored.role !== "lab_tech") {
      router.push("/login");
      return;
    }
    setUser(stored);
    loadAll();
  }, [router, loadAll]);

  if (!user) return null;

  const navItems: NavItem[] = [
    { id: "collections", label: "Assigned Collections", icon: <Microscope className="w-4 h-4" /> },
    { id: "availability", label: "Service Area & Status", icon: <Settings className="w-4 h-4" /> },
  ];

  async function handleStatus(taskId: string, status: string) {
    try {
      await apiFetch(`/api/lab/collections/${taskId}/status`, { method: "PATCH", body: JSON.stringify({ status }) });
      notify(`Updated ${taskId} to ${status}`);
      loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Update failed.", "error");
    }
  }

  async function handleSaveAvailability(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/api/lab/availability", { method: "PATCH", body: JSON.stringify({ area, available }) });
      notify("Availability updated.");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to save availability.", "error");
    }
  }

  return (
    <PortalShell user={user} portalName="Lab Technician Workspace" roleLabel="Lab Technician Portal" navItems={navItems} activeTab={tab} onTabChange={setTab}>
      <div className="grid gap-4 sm:grid-cols-3 mb-6">
        <MetricTile label="Assigned Collections" value={stats.assigned} icon={<LayoutDashboard className="w-4 h-4" />} />
        <MetricTile label="Pending Visits" value={stats.pending} />
        <MetricTile label="Completed" value={stats.completed} tone="teal" icon={<CheckCircle2 className="w-4 h-4" />} />
      </div>

      {tab === "collections" && (
        <div className="hs-card p-6 space-y-3">
          <h2 className="text-base font-semibold text-[#0f172a]">Home Sample Collections</h2>
          {collections.length === 0 ? (
            <p className="text-sm text-[var(--muted)]">No sample collections assigned yet.</p>
          ) : (
            collections.map((c) => (
              <div key={c.task_id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-lg border border-[var(--border)] bg-[var(--surface-muted)]/35 p-4">
                <div>
                  <div className="text-sm font-semibold text-[var(--ink)]">{c.summary}</div>
                  <div className="text-xs text-[var(--muted)]">{c.patient_name} ({c.patient_id}) • {c.location} • {c.scheduled_time}</div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={c.status} />
                  <div className="w-44">
                    <GlideSelect
                      options={COLLECTION_OPTIONS}
                      value={c.status}
                      onChange={(val) => handleStatus(c.task_id, val)}
                      ariaLabel={`Collection status for ${c.task_id}`}
                      size="sm"
                      menuWidth={210}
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

      {tab === "availability" && (
        <form onSubmit={handleSaveAvailability} className="hs-card p-6 max-w-md space-y-4">
          <h2 className="text-base font-semibold text-[var(--ink)]">Technician Availability</h2>
          <div>
            <label className="block text-xs font-semibold mb-1">Service Area</label>
            <input className="hs-input" value={area} onChange={(e) => setArea(e.target.value)} />
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={available} onChange={(e) => setAvailable(e.target.checked)} />
            Available for home sample collections
          </label>
          <button type="submit" className="hs-btn-primary">Save availability</button>
        </form>
      )}

      <Toast message={toast.msg} type={toast.type} onClose={() => setToast({ msg: "", type: "ok" })} />
    </PortalShell>
  );
}
