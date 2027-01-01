"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  Calendar,
  FileText,
  LayoutDashboard,
  Loader2,
  Mail,
  Microscope,
  Pill,
  Plus,
  Trash2,
  Users,
} from "lucide-react";
import { AuthUser, apiFetch, getStoredUser } from "@/lib/api";
import { MetricTile, NavItem, PortalShell, StatusBadge, Toast } from "@/components/PortalShell";
import ReportViewerCard, { ReportRecord } from "@/components/ReportViewerCard";

export default function DoctorPortal() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [tab, setTab] = useState("overview");
  const [dash, setDash] = useState<Record<string, unknown> | null>(null);
  const [patients, setPatients] = useState<Array<Record<string, string>>>([]);
  const [selectedPatient, setSelectedPatient] = useState<Record<string, unknown> | null>(null);
  const [toast, setToast] = useState<{ msg: string; type: "ok" | "error" }>({ msg: "", type: "ok" });

  // Forms
  const [slotTime, setSlotTime] = useState("2027-01-05 10:30");
  const [visitType, setVisitType] = useState("teleconsultation");
  const [rxForm, setRxForm] = useState({ patient_id: "P001", item: "", strength: "500mg", dosage: "1 tab", frequency: "Twice daily", duration: "5 days", quantity: 10, notes: "" });
  const [testForm, setTestForm] = useState({ patient_id: "P001", test_name: "", notes: "", request_home_collection: true });
  const [demandForm, setDemandForm] = useState({ patient_id: "P001", test_name: "", reason: "" });
  const [demandBusy, setDemandBusy] = useState(false);
  const [busyKey, setBusyKey] = useState<string>("");
  const [noteText, setNoteText] = useState("");

  const notify = (msg: string, type: "ok" | "error" = "ok") => setToast({ msg, type });

  const loadAll = useCallback(async () => {
    try {
      const [d, p] = await Promise.all([
        apiFetch<Record<string, unknown>>("/api/doctor/dashboard"),
        apiFetch<{ items: Array<Record<string, string>> }>("/api/doctor/patients"),
      ]);
      setDash(d);
      setPatients(p.items);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to load doctor dashboard.", "error");
    }
  }, []);

  useEffect(() => {
    const stored = getStoredUser();
    if (!stored || stored.role !== "doctor") {
      router.push("/login");
      return;
    }
    setUser(stored);
    loadAll();
  }, [router, loadAll]);

  if (!user || !dash) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-4 bg-[var(--bg)] text-sm text-[var(--muted)]">
        <span>Loading doctor portal...</span>
        <div className="flex items-center gap-3">
          <button onClick={() => loadAll()} className="hs-btn-ghost text-xs">Retry</button>
          <button onClick={() => router.replace("/login")} className="hs-btn-primary text-xs">Sign in again</button>
        </div>
      </div>
    );
  }

  const stats = dash.stats as Record<string, number>;
  const slots = (dash.slots as Array<Record<string, string | number>>) || [];
  const prescriptions = (dash.prescriptions as Array<Record<string, string>>) || [];
  const reports = (dash.reports as Array<Record<string, unknown>>) || [];
  const alerts = (dash.adherence_alerts as Array<Record<string, string>>) || [];

  const navItems: NavItem[] = [
    { id: "overview", label: "Clinical Overview", icon: <LayoutDashboard className="w-4 h-4" /> },
    { id: "patients", label: "Assigned Patients", icon: <Users className="w-4 h-4" /> },
    { id: "slots", label: "Availability Slots", icon: <Calendar className="w-4 h-4" /> },
    { id: "prescriptions", label: "Prescriptions (Rx)", icon: <Pill className="w-4 h-4" /> },
    { id: "labs", label: "Lab Orders & Reports", icon: <Microscope className="w-4 h-4" /> },
  ];

  async function viewPatient(pid: string) {
    if (busyKey) return;
    setBusyKey(`chart:${pid}`);
    try {
      const detail = await apiFetch<Record<string, unknown>>(`/api/doctor/patients/${pid}`);
      setSelectedPatient(detail);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Cannot access patient.", "error");
    } finally {
      setBusyKey("");
    }
  }

  async function handleCreateSlot(e: React.FormEvent) {
    e.preventDefault();
    if (busyKey) return;
    setBusyKey("slot");
    try {
      await apiFetch("/api/doctor/slots", { method: "POST", body: JSON.stringify({ slot_time: slotTime, visit_type: visitType }) });
      notify("Slot added.");
      loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to add slot.", "error");
    } finally {
      setBusyKey("");
    }
  }

  async function handleDeleteSlot(slotId: string) {
    if (busyKey) return;
    setBusyKey(`del:${slotId}`);
    try {
      await apiFetch(`/api/doctor/slots/${slotId}`, { method: "DELETE" });
      notify("Slot removed.");
      loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to remove slot.", "error");
    } finally {
      setBusyKey("");
    }
  }

  async function handleIssueRx(e: React.FormEvent) {
    e.preventDefault();
    if (busyKey) return;
    setBusyKey("rx");
    try {
      const res = await apiFetch<{ message: string }>("/api/doctor/prescriptions", {
        method: "POST",
        body: JSON.stringify({ ...rxForm, quantity: Number(rxForm.quantity) }),
      });
      notify(res.message);
      setRxForm({ ...rxForm, item: "", notes: "" });
      loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to issue prescription.", "error");
    } finally {
      setBusyKey("");
    }
  }

  async function handleIssueTest(e: React.FormEvent) {
    e.preventDefault();
    if (busyKey) return;
    setBusyKey("test");
    try {
      const res = await apiFetch<{ message: string }>("/api/doctor/test-orders", {
        method: "POST",
        body: JSON.stringify(testForm),
      });
      notify(res.message);
      setTestForm({ ...testForm, test_name: "", notes: "" });
      loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to create test order.", "error");
    } finally {
      setBusyKey("");
    }
  }

  async function handleAddNote(pid: string) {
    if (!noteText.trim() || busyKey) return;
    setBusyKey("note");
    try {
      await apiFetch("/api/doctor/notes", { method: "POST", body: JSON.stringify({ patient_id: pid, note_text: noteText }) });
      notify("Clinical note saved.");
      setNoteText("");
      const detail = await apiFetch<Record<string, unknown>>(`/api/doctor/patients/${pid}`);
      setSelectedPatient(detail);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to save note.", "error");
    } finally {
      setBusyKey("");
    }
  }

  async function handleDemandReportEmail(e: React.FormEvent) {
    e.preventDefault();
    if (demandBusy) return;
    setDemandBusy(true);
    try {
      const res = await apiFetch<{ message: string }>("/api/doctor/reports/request-email", {
        method: "POST",
        body: JSON.stringify(demandForm),
      });
      notify(res.message);
      setDemandForm({ ...demandForm, test_name: "", reason: "" });
      loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to send report request email.", "error");
    } finally {
      setDemandBusy(false);
    }
  }

  async function handleReviewReport(labId: string) {
    if (busyKey) return;
    setBusyKey(`review:${labId}`);
    try {
      await apiFetch(`/api/doctor/reports/${labId}/review`, { method: "POST" });
      notify("Report marked reviewed.");
      loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Review failed.", "error");
    } finally {
      setBusyKey("");
    }
  }

  return (
    <PortalShell user={user} portalName={`Doctor Workspace — ${user.name}`} roleLabel="Doctor Portal" navItems={navItems} activeTab={tab} onTabChange={setTab}>
      {tab === "overview" && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <MetricTile label="Assigned Patients" value={stats.total_patients} icon={<Users className="w-4 h-4" />} />
            <MetricTile label="Open Slots" value={stats.open_slots} tone="teal" icon={<Calendar className="w-4 h-4" />} />
            <MetricTile label="Active Prescriptions" value={stats.active_prescriptions} icon={<Pill className="w-4 h-4" />} />
            <MetricTile label="Adherence Alerts" value={stats.adherence_alerts} tone="danger" icon={<AlertTriangle className="w-4 h-4" />} />
          </div>
          <div className="hs-card p-6">
            <h2 className="text-base font-semibold text-[#0f172a] mb-3">Recent Non-Adherence Escalations</h2>
            {alerts.length === 0 ? (
              <p className="text-sm text-[#475569]">No escalated non-adherence alerts.</p>
            ) : (
              <div className="space-y-2">
                {alerts.map((a, i) => (
                  <div key={i} className="flex items-center justify-between rounded-lg border border-[#fecaca] bg-[#fef2f2]/40 p-3 text-sm">
                    <span>{a.patient_id} — {a.medicine} ({a.reason || a.response})</span>
                    <StatusBadge status="escalated" />
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "patients" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="hs-card p-6 space-y-3">
            <h2 className="text-base font-semibold text-[#0f172a]">Assigned Patients</h2>
            {patients.map((p) => (
              <div key={p.patient_id} className="flex items-center justify-between rounded-lg border border-[#e2e8f0] p-4">
                <div>
                  <div className="text-sm font-semibold">{p.name} ({p.patient_id})</div>
                  <div className="text-xs text-[#475569]">{p.location} • {p.language}</div>
                </div>
                <button
                  type="button"
                  disabled={Boolean(busyKey)}
                  onClick={() => viewPatient(p.patient_id)}
                  className="hs-btn-ghost text-xs disabled:opacity-55 cursor-pointer"
                >
                  {busyKey === `chart:${p.patient_id}` ? <><Loader2 className="w-3.5 h-3.5 animate-spin" /> Loading...</> : "Open chart"}
                </button>
              </div>
            ))}
          </div>
          <div className="hs-card p-6">
            {!selectedPatient ? (
              <p className="text-sm text-[#475569]">Select a patient to view medical history, notes, prescriptions, and check-ins.</p>
            ) : (
              <div className="space-y-4">
                <h3 className="text-lg font-semibold text-[#0f172a]">
                  {(selectedPatient.patient as Record<string, string>).name}
                </h3>
                <div className="text-xs text-[#475569]">
                  History: {(selectedPatient.medical_profile as Record<string, string> | null)?.medical_history || "None"}<br />
                  Allergies: {(selectedPatient.medical_profile as Record<string, string> | null)?.allergies || "None"}
                </div>
                <div className="space-y-2 border-t border-[#f1f5f9] pt-3">
                  <textarea className="hs-input" placeholder="Add clinical note..." value={noteText} onChange={(e) => setNoteText(e.target.value)} />
                  <button
                    type="button"
                    disabled={Boolean(busyKey)}
                    onClick={() => handleAddNote((selectedPatient.patient as Record<string, string>).patient_id)}
                    className="hs-btn-primary text-xs disabled:opacity-55 cursor-pointer"
                  >
                    {busyKey === "note" ? <><Loader2 className="w-3.5 h-3.5 animate-spin" /> Saving...</> : "Save clinical note"}
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "slots" && (
        <div className="space-y-6">
          <form onSubmit={handleCreateSlot} className="hs-card p-6 grid gap-3 sm:grid-cols-3">
            <input className="hs-input" value={slotTime} onChange={(e) => setSlotTime(e.target.value)} placeholder="YYYY-MM-DD HH:MM" required />
            <select className="hs-input" value={visitType} onChange={(e) => setVisitType(e.target.value)}>
              <option value="teleconsultation">Teleconsultation</option>
              <option value="opd">OPD Visit</option>
            </select>
            <button type="submit" disabled={Boolean(busyKey)} className="hs-btn-primary disabled:opacity-55 cursor-pointer">
              {busyKey === "slot" ? <><Loader2 className="w-4 h-4 animate-spin" /> Adding...</> : <><Plus className="w-4 h-4" /> Add slot</>}
            </button>
          </form>
          <div className="hs-card p-6 space-y-2">
            {slots.map((s) => (
              <div key={String(s.slot_id)} className="flex items-center justify-between border-b border-[#f1f5f9] pb-2 text-sm">
                <span><span className="font-mono text-xs mr-2">{s.slot_id}</span>{s.slot_time} • {s.visit_type}</span>
                <div className="flex items-center gap-2">
                  <StatusBadge status={s.is_booked ? "booked" : "available"} />
                  {!s.is_booked && (
                    <button
                      type="button"
                      disabled={Boolean(busyKey)}
                      onClick={() => handleDeleteSlot(String(s.slot_id))}
                      className="text-[#b91c1c] hover:opacity-75 disabled:opacity-40 cursor-pointer"
                      aria-label="Delete slot"
                    >
                      {busyKey === `del:${s.slot_id}` ? <Loader2 className="w-4 h-4 animate-spin" /> : <Trash2 className="w-4 h-4" />}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "prescriptions" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <form onSubmit={handleIssueRx} className="hs-card p-6 space-y-3">
            <h2 className="text-base font-semibold text-[#0f172a]">Issue Digital Prescription</h2>
            <select className="hs-input" value={rxForm.patient_id} onChange={(e) => setRxForm({ ...rxForm, patient_id: e.target.value })}>
              {patients.map((p) => <option key={p.patient_id} value={p.patient_id}>{p.name} ({p.patient_id})</option>)}
            </select>
            <input className="hs-input" placeholder="Medicine name" required value={rxForm.item} onChange={(e) => setRxForm({ ...rxForm, item: e.target.value })} />
            <div className="grid grid-cols-2 gap-2">
              <input className="hs-input" placeholder="Strength" value={rxForm.strength} onChange={(e) => setRxForm({ ...rxForm, strength: e.target.value })} />
              <input type="number" min={1} className="hs-input" placeholder="Quantity" value={rxForm.quantity} onChange={(e) => setRxForm({ ...rxForm, quantity: Number(e.target.value) })} />
            </div>
            <input className="hs-input" placeholder="Instructions / notes" value={rxForm.notes} onChange={(e) => setRxForm({ ...rxForm, notes: e.target.value })} />
            <button type="submit" disabled={Boolean(busyKey)} className="hs-btn-primary w-full disabled:opacity-55 cursor-pointer">
              {busyKey === "rx" ? <><Loader2 className="w-4 h-4 animate-spin" /> Issuing prescription...</> : "Issue prescription"}
            </button>
          </form>
          <div className="hs-card p-6 space-y-2">
            <h3 className="text-sm font-semibold text-[#0f172a] mb-2">Issued Prescriptions</h3>
            {prescriptions.map((p) => (
              <div key={p.task_id} className="flex items-center justify-between border-b border-[#f1f5f9] pb-2 text-sm">
                <div>
                  <div className="font-medium">{p.summary}</div>
                  <div className="text-xs font-mono text-[#475569]">{p.task_id} • {p.patient_id}</div>
                </div>
                <StatusBadge status={p.status} />
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "labs" && (
        <div className="space-y-6">
          <div className="grid gap-6 lg:grid-cols-2">
            <form onSubmit={handleIssueTest} className="hs-card p-6 space-y-3">
              <h2 className="text-base font-semibold text-[#0f172a]">Create Lab Test Order</h2>
              <select className="hs-input" value={testForm.patient_id} onChange={(e) => setTestForm({ ...testForm, patient_id: e.target.value })}>
                {patients.map((p) => <option key={p.patient_id} value={p.patient_id}>{p.name} ({p.patient_id})</option>)}
              </select>
              <input className="hs-input" placeholder="Test name (e.g. HbA1c)" required value={testForm.test_name} onChange={(e) => setTestForm({ ...testForm, test_name: e.target.value })} />
              <label className="flex items-center gap-2 text-xs text-[#334155]">
                <input type="checkbox" checked={testForm.request_home_collection} onChange={(e) => setTestForm({ ...testForm, request_home_collection: e.target.checked })} />
                Assign nearest available home lab technician
              </label>
              <button type="submit" disabled={Boolean(busyKey)} className="hs-btn-primary w-full disabled:opacity-55 cursor-pointer">
                {busyKey === "test" ? <><Loader2 className="w-4 h-4 animate-spin" /> Creating order...</> : "Create test order"}
              </button>
            </form>

            <form onSubmit={handleDemandReportEmail} className="hs-card p-6 space-y-3">
              <h2 className="text-base font-semibold text-[#0f172a] flex items-center gap-2">
                <Mail className="w-4 h-4 text-[var(--accent-navy)]" /> Demand Patient Report via Email (Verification)
              </h2>
              <p className="text-xs text-[var(--muted)]">
                Send an official email from your Doctor mailbox asking the patient to upload a report for clinical verification.
              </p>
              <select className="hs-input" value={demandForm.patient_id} onChange={(e) => setDemandForm({ ...demandForm, patient_id: e.target.value })}>
                {patients.map((p) => <option key={p.patient_id} value={p.patient_id}>{p.name} ({p.patient_id})</option>)}
              </select>
              <input
                className="hs-input"
                placeholder="Requested report (e.g. Complete Blood Count)"
                required
                value={demandForm.test_name}
                onChange={(e) => setDemandForm({ ...demandForm, test_name: e.target.value })}
              />
              <input
                className="hs-input"
                placeholder="Verification reason (e.g. Confirm hemoglobin before prescription renewal)"
                required
                minLength={4}
                value={demandForm.reason}
                onChange={(e) => setDemandForm({ ...demandForm, reason: e.target.value })}
              />
              <button type="submit" disabled={demandBusy} className="hs-btn-primary w-full disabled:opacity-60 cursor-pointer">
                {demandBusy ? <><Loader2 className="w-4 h-4 animate-spin" /> Sending Email Request...</> : "Request Report via Email"}
              </button>
            </form>
          </div>

          <div className="hs-card p-6 space-y-4">
            <h3 className="text-base font-semibold text-[#0f172a]">Patient Lab Reports &amp; Plain-Language Summaries</h3>
            {reports.length === 0 ? (
              <p className="text-sm text-[var(--muted)]">No patient lab reports available yet.</p>
            ) : (
              reports.map((r) => (
                <ReportViewerCard
                  key={String(r.lab_id)}
                  report={r as unknown as ReportRecord}
                  onSummaryGenerated={loadAll}
                  onNotify={notify}
                  extraActions={
                    <button
                      type="button"
                      disabled={Boolean(busyKey)}
                      onClick={() => handleReviewReport(String(r.lab_id))}
                      className="hs-btn-ghost text-xs cursor-pointer disabled:opacity-55"
                    >
                      {busyKey === `review:${r.lab_id}` ? <><Loader2 className="w-3.5 h-3.5 animate-spin" /> Reviewing...</> : "Mark reviewed"}
                    </button>
                  }
                />
              ))
            )}
          </div>
        </div>
      )}

      <Toast message={toast.msg} type={toast.type} onClose={() => setToast({ msg: "", type: "ok" })} />
    </PortalShell>
  );
}
