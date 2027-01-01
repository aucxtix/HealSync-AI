"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Activity,
  AlertTriangle,
  Bot,
  Calendar,
  CheckCircle2,
  FileText,
  HeartHandshake,
  History,
  LayoutDashboard,
  Loader2,
  PhoneCall,
  Pill,
  Send,
  Stethoscope,
  Upload,
  User,
  Volume2,
} from "lucide-react";
import {
  API_BASE,
  AuthUser,
  apiFetch,
  getStoredUser,
  getToken,
} from "@/lib/api";
import {
  MetricTile,
  NavItem,
  PortalShell,
  StatusBadge,
  Toast,
} from "@/components/PortalShell";
import ReportViewerCard, { ReportRecord } from "@/components/ReportViewerCard";
import { DoodleFileUpload } from "@/components/UiverseElements";
import { PatientConsentAndReminders } from "@/components/ContinuityWidgets";
import BellToggle from "@/components/BellToggle";

interface TaskRow {
  task_id: string;
  type: string;
  status: string;
  summary: string;
  deadline: string;
  payload_obj?: Record<string, unknown>;
}

interface DashboardData {
  patient: Record<string, string>;
  assigned_doctor: Record<string, string> | null;
  medical_profile: Record<string, string> | null;
  appointments: TaskRow[];
  prescriptions: TaskRow[];
  orders: TaskRow[];
  reminders: TaskRow[];
  pending_approvals: TaskRow[];
  reports: Array<Record<string, unknown>>;
  recovery_checkins: Array<Record<string, string>>;
  adherence_logs: Array<Record<string, string>>;
  adherence_pct: number;
}

interface MatchedDoctor {
  doctor_id: string;
  name: string;
  specialty: string;
  location: string;
  languages: string;
  qualification: string;
  opd_schedule: string;
  match_score: number;
  reasons: string[];
  available_slots: Array<{ slot_id: string; slot_time: string; visit_type: string }>;
}

export default function PatientPortal() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [tab, setTab] = useState("overview");
  const [dash, setDash] = useState<DashboardData | null>(null);
  const [toast, setToast] = useState<{ msg: string; type: "ok" | "error" }>({ msg: "", type: "ok" });

  // Doctor matching
  const [specialty, setSpecialty] = useState("");
  const [locationFilter, setLocationFilter] = useState("");
  const [languageFilter, setLanguageFilter] = useState("");
  const [doctors, setDoctors] = useState<MatchedDoctor[]>([]);

  // AI Chat
  const [chatInput, setChatInput] = useState("");
  const [chatSession, setChatSession] = useState("");
  const [chatLog, setChatLog] = useState<Array<{ role: "user" | "bot"; text: string; emergency?: boolean }>>([]);
  const [chatBusy, setChatBusy] = useState(false);

  // Adherence & voice
  const [adhMed, setAdhMed] = useState("Paracetamol 500mg");
  const [adhReason, setAdhReason] = useState("");
  const [adherenceBusy, setAdherenceBusy] = useState<"" | "YES" | "NO" | "IGNORE">("");
  const adherenceLockRef = useRef(false);
  const [voiceBusy, setVoiceBusy] = useState(false);
  const [bookBusy, setBookBusy] = useState("");
  const [formBusy, setFormBusy] = useState("");
  const formLockRef = useRef(false);
  const [voiceUrl, setVoiceUrl] = useState("");
  const [voiceScript, setVoiceScript] = useState("");
  const [voiceStatus, setVoiceStatus] = useState("");
  const [alertsEnabled, setAlertsEnabled] = useState(true);

  useEffect(() => {
    try {
      const saved = localStorage.getItem("healsync_patient_alerts");
      if (saved === "0") setAlertsEnabled(false);
    } catch {
      // ignore storage errors
    }
  }, []);

  // Recovery
  const [checkinText, setCheckinText] = useState("");

  // Reports
  const [reportTestName, setReportTestName] = useState("");
  const [reportFile, setReportFile] = useState<File | null>(null);

  // Emergency
  const [emSymptoms, setEmSymptoms] = useState("");
  const [emLocation, setEmLocation] = useState("");
  const [emRequests, setEmRequests] = useState<Array<Record<string, string>>>([]);

  // Sponsorship
  const [sponsorAmt, setSponsorAmt] = useState("100");
  const [impact, setImpact] = useState<Record<string, number> | null>(null);

  // History & medical profile
  const [historyItems, setHistoryItems] = useState<Array<Record<string, string>>>([]);
  const [medHistory, setMedHistory] = useState("");
  const [allergies, setAllergies] = useState("");
  const [symptoms, setSymptoms] = useState("");

  const notify = (msg: string, type: "ok" | "error" = "ok") => setToast({ msg, type });

  const loadDashboard = useCallback(async () => {
    try {
      const data = await apiFetch<DashboardData>("/api/patients/me/dashboard");
      setDash(data);
      setMedHistory(data.medical_profile?.medical_history || "");
      setAllergies(data.medical_profile?.allergies || "");
      setSymptoms(data.medical_profile?.current_symptoms || "");
      setEmLocation(data.patient?.location || "");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to load dashboard.", "error");
    }
  }, []);

  const loadDoctors = useCallback(async () => {
    const q = new URLSearchParams();
    if (specialty) q.set("specialty", specialty);
    if (locationFilter) q.set("location", locationFilter);
    if (languageFilter) q.set("language", languageFilter);
    try {
      const res = await apiFetch<{ items: MatchedDoctor[] }>(`/api/doctors/match?${q.toString()}`);
      setDoctors(res.items);
    } catch {
      // ignore
    }
  }, [specialty, locationFilter, languageFilter]);

  useEffect(() => {
    const stored = getStoredUser();
    if (!stored || stored.role !== "patient" || !getToken()) {
      router.replace("/login");
      return;
    }
    setUser(stored);
    loadDashboard();
    loadDoctors();
    apiFetch<{ metrics: Record<string, number> }>("/api/sponsorship/metrics")
      .then((r) => setImpact(r.metrics))
      .catch(() => {});
    apiFetch<{ items: Array<Record<string, string>> }>("/api/patients/me/history")
      .then((r) => setHistoryItems(r.items))
      .catch(() => {});
  }, [router, loadDashboard, loadDoctors]);

  if (!user || !dash) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-4 bg-[var(--bg)] text-sm text-[var(--muted)]">
        <span>Loading patient workspace...</span>
        <div className="flex items-center gap-3">
          <button onClick={() => loadDashboard()} className="hs-btn-ghost text-xs">Retry</button>
          <button onClick={() => { router.replace("/login"); }} className="hs-btn-primary text-xs">Sign in again</button>
        </div>
      </div>
    );
  }

  const navItems: NavItem[] = [
    { id: "overview", label: "Overview", icon: <LayoutDashboard className="w-4 h-4" /> },
    { id: "ai", label: "AI Care Assistant", icon: <Bot className="w-4 h-4" /> },
    { id: "doctors", label: "Doctors & Booking", icon: <Stethoscope className="w-4 h-4" /> },
    { id: "orders", label: "Rx & Orders", icon: <Pill className="w-4 h-4" />, badge: dash.pending_approvals.length },
    { id: "adherence", label: "Adherence & Voice", icon: <Volume2 className="w-4 h-4" /> },
    { id: "recovery", label: "Recovery Check-ins", icon: <Activity className="w-4 h-4" /> },
    { id: "reports", label: "Medical Reports", icon: <FileText className="w-4 h-4" /> },
    { id: "sponsor", label: "Sponsor a Delivery", icon: <HeartHandshake className="w-4 h-4" /> },
    { id: "history", label: "Activity & Profile", icon: <History className="w-4 h-4" /> },
  ];

  async function handleApprove(taskId: string) {
    try {
      const res = await apiFetch<{ message: string }>(`/api/appointments/${taskId}/approve`, { method: "POST" });
      notify(res.message);
      loadDashboard();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Approval failed.", "error");
    }
  }

  async function handleDecline(taskId: string) {
    try {
      const res = await apiFetch<{ message: string }>(`/api/appointments/${taskId}/decline`, { method: "POST" });
      notify(res.message);
      loadDashboard();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Decline failed.", "error");
    }
  }

  async function handleBookSlot(slotId: string) {
    if (bookBusy) return;
    setBookBusy(slotId);
    try {
      const res = await apiFetch<{ summary: string }>("/api/appointments/book", {
        method: "POST",
        body: JSON.stringify({ slot_id: slotId }),
      });
      notify(`Proposed: ${res.summary}. Approve it in Overview or Rx & Orders.`);
      await loadDashboard();
      await loadDoctors();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Booking failed.", "error");
    } finally {
      setBookBusy("");
    }
  }

  async function handleChatSend(e: React.FormEvent) {
    e.preventDefault();
    if (!chatInput.trim() || chatBusy) return;
    const text = chatInput.trim();
    setChatInput("");
    setChatLog((prev) => [...prev, { role: "user", text }]);
    setChatBusy(true);
    try {
      const res = await apiFetch<{ session_id: string; reply: string; emergency: boolean }>("/api/ai/chat", {
        method: "POST",
        body: JSON.stringify({ message: text, session_id: chatSession }),
      });
      setChatSession(res.session_id);
      setChatLog((prev) => [...prev, { role: "bot", text: res.reply, emergency: res.emergency }]);
      loadDashboard();
    } catch (err) {
      setChatLog((prev) => [
        ...prev,
        { role: "bot", text: err instanceof Error ? err.message : "AI assistant unavailable." },
      ]);
    } finally {
      setChatBusy(false);
    }
  }

  async function handleAdherence(response: "YES" | "NO" | "IGNORE") {
    if (adherenceLockRef.current || adherenceBusy) return;
    adherenceLockRef.current = true;
    setAdherenceBusy(response);
    try {
      const res = await apiFetch<{ voice_escalation_triggered: boolean }>("/api/adherence/respond", {
        method: "POST",
        body: JSON.stringify({ medicine: adhMed, response, reason: adhReason }),
      });
      notify(
        res.voice_escalation_triggered
          ? "Repeated miss detected. Voice reminder triggered and doctor notified."
          : `Logged response: ${response}`
      );
      setAdhReason("");
      await loadDashboard();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to log adherence.", "error");
    } finally {
      adherenceLockRef.current = false;
      setAdherenceBusy("");
    }
  }

  async function handleGenerateVoice() {
    if (voiceBusy) return;
    setVoiceBusy(true);
    try {
      const res = await apiFetch<{ script: string; tts_status: string; audio_url: string }>(
        "/api/voice/generate",
        { method: "POST", body: JSON.stringify({ medicine: adhMed }) }
      );
      setVoiceScript(res.script);
      setVoiceStatus(res.tts_status);
      // Fetch authenticated audio blob for playback
      const audioResp = await fetch(`${API_BASE}${res.audio_url}`, {
        headers: { Authorization: `Bearer ${getToken()}` },
      });
      if (audioResp.ok) {
        const blob = await audioResp.blob();
        setVoiceUrl(URL.createObjectURL(blob));
      }
      notify("Voice reminder generated.");
    } catch (err) {
      notify(err instanceof Error ? err.message : "Voice generation failed.", "error");
    } finally {
      setVoiceBusy(false);
    }
  }

  async function handleCheckin(e: React.FormEvent) {
    e.preventDefault();
    if (!checkinText.trim()) return;
    try {
      const res = await apiFetch<{ trend: string; severity: string; emergency_escalated: boolean }>(
        "/api/recovery/checkins",
        { method: "POST", body: JSON.stringify({ text: checkinText }) }
      );
      notify(
        res.emergency_escalated
          ? "Emergency escalation triggered! Call 112 immediately."
          : `Check-in saved: ${res.trend} (${res.severity})`
      );
      setCheckinText("");
      loadDashboard();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Check-in failed.", "error");
    }
  }

  async function handleUploadReport(e: React.FormEvent) {
    e.preventDefault();
    if (!reportFile || !reportTestName.trim() || formLockRef.current) return;
    formLockRef.current = true;
    setFormBusy("report");
    const fd = new FormData();
    fd.append("test_name", reportTestName);
    fd.append("summary", `Uploaded by patient: ${reportTestName}`);
    fd.append("file", reportFile);
    try {
      await apiFetch("/api/reports/upload", { method: "POST", body: fd });
      notify("Report uploaded securely.");
      setReportTestName("");
      setReportFile(null);
      await loadDashboard();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Upload failed.", "error");
    } finally {
      formLockRef.current = false;
      setFormBusy("");
    }
  }

  async function handleEmergencySubmit(e: React.FormEvent) {
    e.preventDefault();
    try {
      const res = await apiFetch<{ notice: string }>("/api/emergency/request", {
        method: "POST",
        body: JSON.stringify({ symptoms: emSymptoms, location: emLocation, severity: "high" }),
      });
      notify(res.notice);
      setEmSymptoms("");
      const list = await apiFetch<{ items: Array<Record<string, string>> }>("/api/emergency/requests");
      setEmRequests(list.items);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Emergency request failed.", "error");
    }
  }

  async function handleSponsor(e: React.FormEvent) {
    e.preventDefault();
    if (formLockRef.current) return;
    formLockRef.current = true;
    setFormBusy("sponsor");
    try {
      const res = await apiFetch<{ message: string; metrics: Record<string, number> }>(
        "/api/sponsorship/contribute",
        { method: "POST", body: JSON.stringify({ amount: Number(sponsorAmt) }) }
      );
      setImpact(res.metrics);
      notify(`${res.message} (Sandbox simulation)`);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Contribution failed.", "error");
    } finally {
      formLockRef.current = false;
      setFormBusy("");
    }
  }

  async function handleSaveMedicalProfile(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/api/patients/me/medical-profile", {
        method: "PUT",
        body: JSON.stringify({
          medical_history: medHistory,
          allergies,
          current_symptoms: symptoms,
        }),
      });
      notify("Medical profile updated.");
      loadDashboard();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Save failed.", "error");
    }
  }

  return (
    <PortalShell
      user={user}
      portalName={`Welcome, ${dash.patient.name}`}
      roleLabel="Patient Portal"
      navItems={navItems}
      activeTab={tab}
      onTabChange={setTab}
    >
      {tab === "overview" && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <MetricTile
              label="Assigned Doctor"
              value={dash.assigned_doctor?.name || "Unassigned"}
              hint={dash.assigned_doctor?.specialty}
              icon={<Stethoscope className="w-4 h-4" />}
            />
            <MetricTile
              label="Medication Adherence"
              value={`${dash.adherence_pct}%`}
              hint={`${dash.adherence_logs.length} logged response(s)`}
              tone="teal"
              icon={<CheckCircle2 className="w-4 h-4" />}
            />
            <MetricTile
              label="Active Prescriptions"
              value={dash.prescriptions.filter((p) => p.status === "active").length}
              hint={`${dash.orders.length} pharmacy order(s)`}
              icon={<Pill className="w-4 h-4" />}
            />
            <MetricTile
              label="Pending Approvals"
              value={dash.pending_approvals.length}
              hint="Human-in-the-loop confirmation"
              icon={<Calendar className="w-4 h-4" />}
            />
          </div>

          {dash.pending_approvals.length > 0 && (
            <div className="hs-card p-6 border-[#fde68a] bg-[#fffbeb]/40">
              <h2 className="text-sm font-semibold text-[#92400e] mb-3">Action Required — Pending Approvals</h2>
              <div className="space-y-3">
                {dash.pending_approvals.map((p) => (
                  <div key={p.task_id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-lg bg-white border border-[#e2e8f0] p-4">
                    <div>
                      <div className="text-sm font-semibold text-[#0f172a]">{p.summary}</div>
                      <div className="text-xs text-[#475569] font-mono mt-0.5">{p.task_id} • {p.type}</div>
                    </div>
                    <div className="flex gap-2">
                      <button onClick={() => handleApprove(p.task_id)} className="hs-btn-teal text-xs">Approve</button>
                      <button onClick={() => handleDecline(p.task_id)} className="hs-btn-ghost text-xs">Decline</button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="hs-card p-6">
              <h2 className="text-base font-semibold text-[#0f172a] mb-4">Upcoming Reminders</h2>
              {dash.reminders.length === 0 ? (
                <p className="text-sm text-[#475569]">No reminders scheduled yet.</p>
              ) : (
                <div className="space-y-3">
                  {dash.reminders.slice(0, 5).map((r) => (
                    <div key={r.task_id} className="flex items-start justify-between gap-3 border-b border-[#f1f5f9] pb-3 last:border-0">
                      <div>
                        <div className="text-sm font-medium text-[#0f172a]">{r.summary}</div>
                        <div className="text-xs text-[#475569] mt-0.5">{r.deadline}</div>
                      </div>
                      <StatusBadge status={r.status} />
                    </div>
                  ))}
                </div>
              )}
            </div>

          </div>

          <PatientConsentAndReminders onNotify={notify} />
        </div>
      )}

      {tab === "ai" && (
        <div className="hs-card p-6 flex flex-col h-[72vh]">
          <div className="border-b border-[#e2e8f0] pb-3 mb-4">
            <h2 className="text-base font-semibold text-[#0f172a]">HealSync AI Care Coordinator</h2>
            <p className="text-xs text-[#475569]">
              Proposal-only multi-agent assistant. Emergencies bypass AI immediately.
            </p>
          </div>
          <div className="flex-1 overflow-y-auto space-y-3 pr-1">
            {chatLog.length === 0 && (
              <p className="text-sm text-[#475569]">
                Try: &ldquo;Find a General Medicine doctor in Mumbai&rdquo; or &ldquo;Check my lab reports&rdquo;.
              </p>
            )}
            {chatLog.map((m, i) => (
              <div
                key={i}
                className={`max-w-[85%] rounded-xl px-4 py-3 text-sm whitespace-pre-wrap ${
                  m.role === "user"
                    ? "ml-auto bg-[#0f172a] text-white"
                    : m.emergency
                    ? "bg-[#fef2f2] border border-[#fecaca] text-[#991b1b]"
                    : "bg-[#f1f5f9] text-[#0f172a]"
                }`}
              >
                {m.text}
              </div>
            ))}
          </div>
          <form onSubmit={handleChatSend} className="mt-4 flex gap-2">
            <input
              className="hs-input flex-1"
              placeholder="Ask about appointments, medicines, lab reports, or reminders..."
              value={chatInput}
              onChange={(e) => setChatInput(e.target.value)}
            />
            <button type="submit" disabled={chatBusy} className="hs-btn-primary">
              {chatBusy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
              {chatBusy ? "Thinking..." : "Send"}
            </button>
          </form>
        </div>
      )}

      {tab === "doctors" && (
        <div className="space-y-6">
          <div className="hs-card p-5 grid gap-3 sm:grid-cols-4">
            <input className="hs-input" placeholder="Specialty (e.g. General)" value={specialty} onChange={(e) => setSpecialty(e.target.value)} />
            <input className="hs-input" placeholder="Location (e.g. Mumbai)" value={locationFilter} onChange={(e) => setLocationFilter(e.target.value)} />
            <input className="hs-input" placeholder="Language (e.g. Hindi)" value={languageFilter} onChange={(e) => setLanguageFilter(e.target.value)} />
            <button onClick={loadDoctors} className="hs-btn-primary">Match doctors</button>
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            {doctors.map((d) => (
              <div key={d.doctor_id} className="hs-card p-6 space-y-4">
                <div className="flex items-start justify-between">
                  <div>
                    <h3 className="text-lg font-semibold text-[#0f172a]">{d.name}</h3>
                    <p className="text-xs text-[#475569]">{d.specialty} • {d.qualification}</p>
                    <p className="text-xs text-[#475569] mt-1">{d.location} • Languages: {d.languages}</p>
                    <p className="text-xs text-[#0f766e] mt-1">{d.opd_schedule}</p>
                  </div>
                  <StatusBadge status={`Score ${d.match_score}`} />
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {d.reasons.map((r) => (
                    <span key={r} className="rounded bg-[#f0fdfa] px-2 py-0.5 text-[11px] font-medium text-[#0f766e]">{r}</span>
                  ))}
                </div>
                <div className="space-y-2 pt-2 border-t border-[#f1f5f9]">
                  <div className="text-xs font-semibold text-[#334155]">Available Slots</div>
                  {d.available_slots.length === 0 ? (
                    <p className="text-xs text-[#475569]">No free slots available.</p>
                  ) : (
                    <div className="flex flex-wrap gap-2">
                      {d.available_slots.map((s) => (
                        <button
                          key={s.slot_id}
                          disabled={Boolean(bookBusy)}
                          onClick={() => handleBookSlot(s.slot_id)}
                          className="hs-btn-ghost text-xs disabled:opacity-50"
                        >
                          {bookBusy === s.slot_id && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                          {s.slot_time} ({s.visit_type})
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "orders" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="hs-card p-6">
            <h2 className="text-base font-semibold text-[#0f172a] mb-4">Active Prescriptions</h2>
            <div className="space-y-3">
              {dash.prescriptions.map((p) => (
                <div key={p.task_id} className="rounded-lg border border-[#e2e8f0] p-4 flex items-center justify-between">
                  <div>
                    <div className="text-sm font-semibold">{p.summary}</div>
                    <div className="text-xs font-mono text-[#475569]">{p.task_id}</div>
                  </div>
                  <StatusBadge status={p.status} />
                </div>
              ))}
            </div>
          </div>
          <div className="hs-card p-6">
            <h2 className="text-base font-semibold text-[#0f172a] mb-4">Pharmacy Orders & Delivery</h2>
            {dash.orders.length === 0 ? (
              <p className="text-sm text-[#475569]">No pharmacy orders yet.</p>
            ) : (
              <div className="space-y-3">
                {dash.orders.map((o) => (
                  <div key={o.task_id} className="rounded-lg border border-[#e2e8f0] p-4">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-semibold">{o.summary}</span>
                      <StatusBadge status={String(o.payload_obj?.delivery_status || o.status)} />
                    </div>
                    <div className="text-xs font-mono text-[#475569] mt-1">{o.task_id}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "adherence" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="hs-card p-6 space-y-4">
            <h2 className="text-base font-semibold text-[#0f172a]">Log Medicine Dose Response</h2>
            <input className="hs-input" value={adhMed} onChange={(e) => setAdhMed(e.target.value)} placeholder="Medicine name" />
            <input className="hs-input" value={adhReason} onChange={(e) => setAdhReason(e.target.value)} placeholder="Optional reason (e.g. Forgot, side effect)" />
            <div className="flex flex-wrap gap-2">
              <button
                disabled={Boolean(adherenceBusy)}
                onClick={() => handleAdherence("YES")}
                className="hs-btn-teal disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {adherenceBusy === "YES" && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                {adherenceBusy === "YES" ? "Saving..." : "YES — Taken"}
              </button>
              <button
                disabled={Boolean(adherenceBusy)}
                onClick={() => handleAdherence("NO")}
                className="hs-btn-ghost disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {adherenceBusy === "NO" && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                {adherenceBusy === "NO" ? "Saving..." : "NO — Missed"}
              </button>
              <button
                disabled={Boolean(adherenceBusy)}
                onClick={() => handleAdherence("IGNORE")}
                className="hs-btn-danger disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {adherenceBusy === "IGNORE" && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                {adherenceBusy === "IGNORE" ? "Saving..." : "IGNORE"}
              </button>
            </div>
            <div className="pt-4 border-t border-[#f1f5f9] space-y-2">
              <div className="text-xs font-semibold text-[#334155]">Recent Logs</div>
              {dash.adherence_logs.slice(0, 6).map((a, idx) => (
                <div key={idx} className="flex items-center justify-between text-xs border-b border-[#f1f5f9] pb-2">
                  <span>{a.medicine} — {a.reason || "No note"}</span>
                  <StatusBadge status={a.response} />
                </div>
              ))}
            </div>
          </div>

          <div className="hs-card p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-base font-semibold text-[#0f172a]">Sarvam AI Voice Reminder Preview</h2>
              <BellToggle
                size="sm"
                offLabel="Enable alerts"
                onLabel="Alerts on"
                pressed={alertsEnabled}
                count={dash.reminders.length}
                badge
                waves
                clapper
                color="var(--ink)"
                background="var(--surface-muted)"
                onColor="#faf8f5"
                onBackground="#2e8b67"
                onChange={(next) => {
                  setAlertsEnabled(next);
                  try {
                    localStorage.setItem("healsync_patient_alerts", next ? "1" : "0");
                  } catch {
                    // ignore
                  }
                  notify(next ? "Reminder alerts enabled on this device." : "Reminder alerts muted on this device.");
                }}
              />
            </div>
            <p className="text-xs text-[#475569]">
              Preview your multilingual voice reminder. Audio is delivered only to the patient; doctors receive a text-only notice on repeated misses.
            </p>
            <button disabled={voiceBusy} onClick={handleGenerateVoice} className="hs-btn-primary disabled:opacity-60">
              {voiceBusy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Volume2 className="w-4 h-4" />}
              {voiceBusy ? "Generating..." : "Generate voice reminder"}
            </button>
            {voiceScript && (
              <div className="rounded-lg bg-[#f1f5f9] p-4 space-y-3">
                <div className="text-xs font-mono text-[#475569]">{voiceStatus}</div>
                <p className="text-sm text-[#0f172a]">{voiceScript}</p>
                {voiceUrl && <audio controls src={voiceUrl} className="w-full" />}
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "recovery" && (
        <div className="space-y-6">
          <form onSubmit={handleCheckin} className="hs-card p-6 space-y-4">
            <h2 className="text-base font-semibold text-[#0f172a]">Submit Recovery Check-in</h2>
            <textarea
              className="hs-input min-h-[100px]"
              placeholder="e.g. I am better than yesterday, but still have mild fever."
              value={checkinText}
              onChange={(e) => setCheckinText(e.target.value)}
            />
            <button type="submit" className="hs-btn-primary">Submit check-in</button>
          </form>
          <div className="hs-card p-6 space-y-3">
            <h3 className="text-sm font-semibold text-[#0f172a]">Check-in History</h3>
            {dash.recovery_checkins.map((c, i) => (
              <div key={i} className="rounded-lg border border-[#e2e8f0] p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <div className="text-sm text-[#0f172a]">{c.raw_text}</div>
                  <div className="text-xs text-[#475569] mt-1">{c.follow_up}</div>
                </div>
                <div className="flex gap-2">
                  <StatusBadge status={c.trend} />
                  <StatusBadge status={c.severity} />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "reports" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <form onSubmit={handleUploadReport} className="hs-card p-6 space-y-4">
            <h2 className="text-base font-semibold text-[#0f172a]">Upload Medical Report (PDF / JPG / PNG)</h2>
            <input className="hs-input" placeholder="Test name (e.g. Complete Blood Count)" value={reportTestName} onChange={(e) => setReportTestName(e.target.value)} required />
            <div className="flex flex-col items-start gap-2">
              <DoodleFileUpload
                accept=".pdf,.jpg,.jpeg,.png"
                label="Choose report"
                fileName={reportFile?.name}
                onChange={(file) => setReportFile(file)}
              />
            </div>
            <button type="submit" disabled={Boolean(formBusy)} className="hs-btn-primary disabled:opacity-60">
              {formBusy === "report" ? <Loader2 className="w-4 h-4 animate-spin" /> : <Upload className="w-4 h-4" />}
              {formBusy === "report" ? "Uploading..." : "Upload securely"}
            </button>
          </form>
          <div className="hs-card p-6 space-y-3">
            <h2 className="text-base font-semibold text-[#0f172a]">Your Lab Reports &amp; Plain-Language Summaries</h2>
            {dash.reports.length === 0 ? (
              <p className="text-sm text-[var(--muted)]">No lab reports uploaded yet.</p>
            ) : (
              dash.reports.map((r) => (
                <ReportViewerCard
                  key={String(r.lab_id)}
                  report={r as unknown as ReportRecord}
                  onSummaryGenerated={loadDashboard}
                  onNotify={notify}
                />
              ))
            )}
          </div>
        </div>
      )}

      {tab === "sponsor" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <form onSubmit={handleSponsor} className="hs-card p-6 space-y-4">
            <h2 className="text-base font-semibold text-[#0f172a]">Sponsor Someone&apos;s Medicine Delivery</h2>
            <p className="text-xs text-[#475569]">Optional contribution to the subsidized delivery pool. Test mode — payments are simulated.</p>
            <input type="number" min="1" className="hs-input" value={sponsorAmt} onChange={(e) => setSponsorAmt(e.target.value)} />
            <button type="submit" disabled={Boolean(formBusy)} className="hs-btn-teal disabled:opacity-60">
              {formBusy === "sponsor" ? <Loader2 className="w-4 h-4 animate-spin" /> : <HeartHandshake className="w-4 h-4" />}
              {formBusy === "sponsor" ? "Processing..." : "Contribute (Sandbox)"}
            </button>
          </form>
          {impact && (
            <div className="grid grid-cols-2 gap-4">
              <MetricTile label="Deliveries Sponsored" value={impact.deliveries_sponsored} />
              <MetricTile label="Pool Supported" value={`₹${impact.delivery_charges_supported}`} tone="teal" />
              <MetricTile label="Reminders Sent" value={impact.reminders_sent} />
              <MetricTile label="Emergencies Routed" value={impact.emergency_escalations_routed} tone="danger" />
            </div>
          )}
        </div>
      )}

      {tab === "history" && (
        <div className="grid gap-6 lg:grid-cols-2">
          <form onSubmit={handleSaveMedicalProfile} className="hs-card p-6 space-y-4">
            <h2 className="text-base font-semibold text-[#0f172a] flex items-center gap-2"><User className="w-4 h-4" /> Medical Profile</h2>
            <div>
              <label className="block text-xs font-semibold mb-1">Medical history</label>
              <textarea className="hs-input" value={medHistory} onChange={(e) => setMedHistory(e.target.value)} />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Allergies</label>
              <input className="hs-input" value={allergies} onChange={(e) => setAllergies(e.target.value)} />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Current symptoms</label>
              <input className="hs-input" value={symptoms} onChange={(e) => setSymptoms(e.target.value)} />
            </div>
            <button type="submit" className="hs-btn-primary">Save profile</button>
          </form>
          <div className="hs-card p-6 space-y-2 max-h-[520px] overflow-y-auto">
            <h2 className="text-base font-semibold text-[#0f172a] mb-3">Chronological Activity History</h2>
            {historyItems.map((h, i) => (
              <div key={i} className="border-b border-[#f1f5f9] pb-2 text-xs">
                <div className="flex justify-between font-medium text-[#0f172a]">
                  <span>{h.action}</span>
                  <span className="font-mono text-[#475569]">{h.created_at}</span>
                </div>
                <div className="text-[#475569]">{h.entity} — {h.details}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      <Toast message={toast.msg} type={toast.type} onClose={() => setToast({ msg: "", type: "ok" })} />
    </PortalShell>
  );
}
