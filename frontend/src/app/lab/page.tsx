"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { CheckCircle2, FileText, LayoutDashboard, Loader2, Microscope, Settings, ShieldCheck, Upload } from "lucide-react";
import { AuthUser, apiFetch, getStoredUser } from "@/lib/api";
import { MetricTile, NavItem, PortalShell, StatusBadge, Toast } from "@/components/PortalShell";
import GlideSelect from "@/components/GlideSelect";
import ReportViewerCard, { ReportRecord } from "@/components/ReportViewerCard";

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
  const [reports, setReports] = useState<ReportRecord[]>([]);
  const [stats, setStats] = useState<Record<string, number>>({ assigned: 0, pending: 0, completed: 0 });
  const [area, setArea] = useState("Mumbai");
  const [available, setAvailable] = useState(true);
  const [uploadForm, setUploadForm] = useState({ patient_id: "P001", test_name: "", summary: "" });
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadBusy, setUploadBusy] = useState(false);
  const [verifyBusy, setVerifyBusy] = useState("");
  const [availBusy, setAvailBusy] = useState(false);
  const [toast, setToast] = useState<{ msg: string; type: "ok" | "error" }>({ msg: "", type: "ok" });

  const notify = (msg: string, type: "ok" | "error" = "ok") => setToast({ msg, type });

  const loadAll = useCallback(async () => {
    try {
      const d = await apiFetch<{ technician: { area: string; available: number } | null; collections: Array<Record<string, string>>; reports?: ReportRecord[]; stats: Record<string, number> }>("/api/lab/dashboard");
      setCollections(d.collections);
      setReports(d.reports || []);
      setStats(d.stats);
      if (d.collections?.[0]?.patient_id) {
        setUploadForm((prev) => ({ ...prev, patient_id: d.collections[0].patient_id }));
      }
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
    { id: "reports", label: "Patient Reports", icon: <FileText className="w-4 h-4" />, badge: reports.length },
    { id: "availability", label: "Service Area & Status", icon: <Settings className="w-4 h-4" /> },
  ];

  async function handleUploadLabReport(e: React.FormEvent) {
    e.preventDefault();
    if (!uploadFile || !uploadForm.test_name.trim() || uploadBusy) return;
    setUploadBusy(true);
    try {
      const fd = new FormData();
      fd.append("patient_id", uploadForm.patient_id.trim());
      fd.append("test_name", uploadForm.test_name.trim());
      fd.append("summary", uploadForm.summary.trim() || `Lab diagnostic upload: ${uploadForm.test_name.trim()}`);
      fd.append("file", uploadFile);
      await apiFetch("/api/reports/upload", { method: "POST", body: fd });
      notify("Lab report uploaded and plain-language summary generated.");
      setUploadForm((prev) => ({ ...prev, test_name: "", summary: "" }));
      setUploadFile(null);
      loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Upload failed.", "error");
    } finally {
      setUploadBusy(false);
    }
  }

  async function handleVerifyReport(labId: string) {
    if (verifyBusy) return;
    setVerifyBusy(labId);
    try {
      await apiFetch(`/api/lab/reports/${encodeURIComponent(labId)}/verify`, { method: "POST" });
      notify(`Report ${labId} marked verified.`);
      loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Verification failed.", "error");
    } finally {
      setVerifyBusy("");
    }
  }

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
    if (availBusy) return;
    setAvailBusy(true);
    try {
      await apiFetch("/api/lab/availability", { method: "PATCH", body: JSON.stringify({ area, available }) });
      notify("Availability updated.");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to save availability.", "error");
    } finally {
      setAvailBusy(false);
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

      {tab === "reports" && (
        <div className="grid gap-6 lg:grid-cols-12">
          <form onSubmit={handleUploadLabReport} className="lg:col-span-4 hs-card p-6 space-y-4 h-fit">
            <h2 className="text-base font-semibold text-[var(--ink)] flex items-center gap-2">
              <Upload className="w-4 h-4 text-[var(--accent-green)]" /> Upload Patient Lab Report
            </h2>
            <div>
              <label className="block text-xs font-semibold mb-1 text-[var(--muted)]">Patient ID</label>
              <input
                className="hs-input"
                placeholder="e.g. P001"
                required
                value={uploadForm.patient_id}
                onChange={(e) => setUploadForm({ ...uploadForm, patient_id: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1 text-[var(--muted)]">Test Name</label>
              <input
                className="hs-input"
                placeholder="e.g. Complete Blood Count (CBC)"
                required
                value={uploadForm.test_name}
                onChange={(e) => setUploadForm({ ...uploadForm, test_name: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1 text-[var(--muted)]">Technician Findings / Note</label>
              <input
                className="hs-input"
                placeholder="Brief clinical note (optional)"
                value={uploadForm.summary}
                onChange={(e) => setUploadForm({ ...uploadForm, summary: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1 text-[var(--muted)]">Report File (PDF / JPG / PNG)</label>
              <input
                type="file"
                accept=".pdf,.jpg,.jpeg,.png"
                required
                onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                className="block w-full text-xs text-[var(--muted)] file:mr-3 file:rounded-lg file:border file:border-[var(--border)] file:bg-[var(--surface-muted)] file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-[var(--ink)] cursor-pointer"
              />
            </div>
            <button type="submit" disabled={uploadBusy} className="hs-btn-primary w-full cursor-pointer disabled:opacity-60">
              {uploadBusy ? "Uploading & Summarizing..." : "Upload & Generate Summary"}
            </button>
          </form>

          <div className="lg:col-span-8 hs-card p-6 space-y-4">
            <h2 className="text-base font-semibold text-[var(--ink)]">Patient Lab Reports &amp; Plain-Language Summaries</h2>
            {reports.length === 0 ? (
              <p className="text-sm text-[var(--muted)]">No lab reports linked to your assigned collections yet.</p>
            ) : (
              reports.map((r) => (
                <ReportViewerCard
                  key={r.lab_id}
                  report={r}
                  onSummaryGenerated={loadAll}
                  onNotify={notify}
                  extraActions={
                    !r.lab_verified ? (
                      <button
                        type="button"
                        disabled={Boolean(verifyBusy)}
                        onClick={() => handleVerifyReport(r.lab_id)}
                        className="hs-btn-primary py-1.5 px-3 text-xs cursor-pointer disabled:opacity-55"
                      >
                        {verifyBusy === r.lab_id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <ShieldCheck className="w-3.5 h-3.5" />}
                        {verifyBusy === r.lab_id ? "Verifying..." : "Verify Report"}
                      </button>
                    ) : null
                  }
                />
              ))
            )}
          </div>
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
          <button type="submit" disabled={availBusy} className="hs-btn-primary disabled:opacity-55 cursor-pointer">
            {availBusy ? <><Loader2 className="w-4 h-4 animate-spin" /> Saving...</> : "Save availability"}
          </button>
        </form>
      )}

      <Toast message={toast.msg} type={toast.type} onClose={() => setToast({ msg: "", type: "ok" })} />
    </PortalShell>
  );
}
