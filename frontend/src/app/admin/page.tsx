"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Activity,
  Bot,
  Download,
  LayoutDashboard,
  Loader2,
  Mail,
  MessageSquareHeart,
  RefreshCw,
  ShieldAlert,
  Users,
} from "lucide-react";
import { API_BASE, AuthUser, apiFetch, getStoredUser, getToken } from "@/lib/api";
import { MetricTile, NavItem, PortalShell, StatusBadge, Toast } from "@/components/PortalShell";
import { AdminLLMModeCard, AdminVerificationsPanel } from "@/components/ContinuityWidgets";
import AdminFeedbackPanel from "@/components/AdminFeedbackPanel";
import AdminEmailAndVoicePanel from "@/components/AdminEmailAndVoicePanel";
import AdminEmailPanel from "@/components/AdminEmailPanel";
import GlideSelect from "@/components/GlideSelect";

const SENDER_ROLE_OPTIONS = [
  { value: "admin", label: "Admin", tag: "Full" },
  { value: "system", label: "System", tag: "Bot" },
  { value: "doctor", label: "Doctor", tag: "Clinical" },
  { value: "pharmacy", label: "Pharmacy", tag: "Orders" },
  { value: "lab", label: "Lab Tech", tag: "Reports" },
  { value: "patient", label: "Patient", tag: "Self" },
];

export default function AdminPortal() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [tab, setTab] = useState("overview");
  const [overview, setOverview] = useState<Record<string, unknown> | null>(null);
  const [users, setUsers] = useState<Array<Record<string, string>>>([]);
  const [audit, setAudit] = useState<Array<Record<string, string>>>([]);
  const [tasks, setTasks] = useState<Array<Record<string, string>>>([]);
  const [emails, setEmails] = useState<Array<Record<string, string>>>([]);
  const [mailboxes, setMailboxes] = useState<Array<Record<string, string | number>>>([]);
  const [matrix, setMatrix] = useState<Array<{ sender_role: string; recipient_role: string; allowed: number; constraint_note: string }>>([]);
  const [templates, setTemplates] = useState<Array<Record<string, string>>>([]);
  const [inboundLog, setInboundLog] = useState<Array<Record<string, string>>>([]);
  const [testForm, setTestForm] = useState({ sender_role: "doctor", recipient: "furatixxx@gmail.com", subject: "Follow-up", body: "I have mild fever" });
  const [testResult, setTestResult] = useState<Record<string, unknown> | null>(null);
  const [auditSearch, setAuditSearch] = useState("");
  const [agentBusy, setAgentBusy] = useState(false);
  const [opsBusy, setOpsBusy] = useState("");
  const [matrixBusy, setMatrixBusy] = useState("");
  const [agentSteps, setAgentSteps] = useState<Array<{ step: string; status: string; detail: string }> | null>(null);
  const [toast, setToast] = useState<{ msg: string; type: "ok" | "error" }>({ msg: "", type: "ok" });

  const notify = (msg: string, type: "ok" | "error" = "ok") => setToast({ msg, type });

  const loadAll = useCallback(async () => {
    try {
      const [ov, us, au, tk, em, mb, mx, tp, gh] = await Promise.all([
        apiFetch<Record<string, unknown>>("/api/admin/overview"),
        apiFetch<{ items: Array<Record<string, string>> }>("/api/admin/users"),
        apiFetch<{ items: Array<Record<string, string>> }>("/api/admin/audit?limit=100"),
        apiFetch<{ items: Array<Record<string, string>> }>("/api/admin/tasks"),
        apiFetch<{ items: Array<Record<string, string>> }>("/api/admin/notifications"),
        apiFetch<{ items: Array<Record<string, string | number>> }>("/api/admin/email-governance/mailboxes"),
        apiFetch<{ items: Array<{ sender_role: string; recipient_role: string; allowed: number; constraint_note: string }> }>("/api/admin/email-governance/matrix"),
        apiFetch<{ items: Array<Record<string, string>> }>("/api/admin/email-governance/templates"),
        apiFetch<{ inbound_log: Array<Record<string, string>> }>("/api/admin/email-governance/history"),
      ]);
      setOverview(ov);
      setUsers(us.items);
      setAudit(au.items);
      setTasks(tk.items);
      setEmails(em.items);
      setMailboxes(mb.items);
      setMatrix(mx.items);
      setTemplates(tp.items);
      setInboundLog(gh.inbound_log);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Failed to load admin overview.", "error");
    }
  }, []);

  useEffect(() => {
    const stored = getStoredUser();
    if (!stored || stored.role !== "admin") {
      router.push("/login");
      return;
    }
    setUser(stored);
    loadAll();
  }, [router, loadAll]);

  if (!user || !overview) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center gap-4 bg-[var(--bg)] text-sm text-[var(--muted)]">
        <span>Loading admin command centre...</span>
        <div className="flex items-center gap-3">
          <button onClick={() => loadAll()} className="hs-btn-ghost text-xs">Retry</button>
          <button onClick={() => router.replace("/login")} className="hs-btn-primary text-xs">Sign in again</button>
        </div>
      </div>
    );
  }

  const counts = overview.counts as Record<string, number>;
  const integrations = overview.integrations as Record<string, { mode: string; status: string; detail: string }>;

  const navItems: NavItem[] = [
    { id: "overview", label: "Command Centre", icon: <LayoutDashboard className="w-4 h-4" /> },
    { id: "users", label: "Accounts & RBAC", icon: <Users className="w-4 h-4" /> },
    { id: "verifications", label: "Onboarding & Verify", icon: <ShieldAlert className="w-4 h-4" /> },
    { id: "tasks", label: "AI Tasks & Healing", icon: <Bot className="w-4 h-4" />, badge: counts.failed_workflows },
    { id: "audit", label: "Global Audit Log", icon: <ShieldAlert className="w-4 h-4" /> },
    { id: "emails", label: "Email Outbox", icon: <Mail className="w-4 h-4" /> },
    { id: "governance", label: "Email Governance", icon: <ShieldAlert className="w-4 h-4" /> },
    { id: "inbox_voice", label: "Inbox & Voice Monitor", icon: <Mail className="w-4 h-4" /> },
    { id: "feedback", label: "Feedback Moderation", icon: <MessageSquareHeart className="w-4 h-4" /> },
  ];

  async function toggleUserStatus(uid: string, current: string) {
    const next = current === "active" ? "suspended" : "active";
    try {
      await apiFetch(`/api/admin/users/${uid}`, { method: "PATCH", body: JSON.stringify({ status: next }) });
      notify(`Account ${uid} set to ${next}`);
      loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Update failed.", "error");
    }
  }

  async function handleRunAgent() {
    setAgentBusy(true);
    try {
      const res = await apiFetch<{ overall: string; steps: Array<{ step: string; status: string; detail: string }> }>("/api/admin/run-agent", { method: "POST" });
      setAgentSteps(res.steps);
      notify(`Agent workflow check complete (${res.overall}).`);
      loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Agent run failed.", "error");
    } finally {
      setAgentBusy(false);
    }
  }

  async function handleSendDue() {
    if (opsBusy) return;
    setOpsBusy("due");
    try {
      const res = await apiFetch<{ sent_count: number }>("/api/admin/reminders/send-due", { method: "POST" });
      notify(`Dispatched ${res.sent_count} due reminder(s).`);
      loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Reminder dispatch failed.", "error");
    } finally {
      setOpsBusy("");
    }
  }

  async function handleHeal() {
    if (opsBusy) return;
    setOpsBusy("heal");
    try {
      const res = await apiFetch<{ result: Record<string, string> }>("/api/admin/heal", { method: "POST" });
      notify(res.result.message || `Healing cycle: ${res.result.status || "complete"}`);
      loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Healing failed.", "error");
    } finally {
      setOpsBusy("");
    }
  }

  async function handleRetryTask(taskId: string) {
    if (opsBusy) return;
    setOpsBusy(`retry:${taskId}`);
    try {
      await apiFetch(`/api/admin/tasks/${taskId}/retry`, { method: "POST" });
      notify(`Task ${taskId} queued for retry.`);
      loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Retry failed.", "error");
    } finally {
      setOpsBusy("");
    }
  }

  async function handleToggleMatrix(sender_role: string, recipient_role: string, current: number) {
    const key = `${sender_role}-${recipient_role}`;
    if (matrixBusy) return;
    setMatrixBusy(key);
    try {
      await apiFetch("/api/admin/email-governance/matrix", {
        method: "PUT",
        body: JSON.stringify({ sender_role, recipient_role, allowed: !current }),
      });
      notify(`Updated policy ${sender_role} → ${recipient_role}`);
      await loadAll();
    } catch (err) {
      notify(err instanceof Error ? err.message : "Policy update blocked.", "error");
    } finally {
      setMatrixBusy("");
    }
  }

  async function handleTestPolicy(e: React.FormEvent) {
    e.preventDefault();
    if (opsBusy) return;
    setOpsBusy("policy");
    try {
      const res = await apiFetch<Record<string, unknown>>("/api/admin/email-governance/test-authorize", {
        method: "POST",
        body: JSON.stringify(testForm),
      });
      setTestResult(res);
    } catch (err) {
      notify(err instanceof Error ? err.message : "Test failed.", "error");
    } finally {
      setOpsBusy("");
    }
  }

  async function handleExportAudit() {
    const resp = await fetch(`${API_BASE}/api/admin/audit/export`, {
      headers: { Authorization: `Bearer ${getToken()}` },
    });
    if (!resp.ok) return notify("Export failed.", "error");
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "healsync_audit_log.csv";
    a.click();
    URL.revokeObjectURL(url);
  }

  const filteredAudit = audit.filter((a) =>
    `${a.actor} ${a.action} ${a.entity} ${a.details}`.toLowerCase().includes(auditSearch.toLowerCase())
  );

  return (
    <PortalShell user={user} portalName="Admin Command Centre" roleLabel="Administrator" navItems={navItems} activeTab={tab} onTabChange={setTab}>
      {tab === "overview" && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <MetricTile label="Patients" value={counts.patients} />
            <MetricTile label="Doctors" value={counts.doctors} />
            <MetricTile label="Active Prescriptions" value={counts.active_prescriptions} tone="teal" />
            <MetricTile label="Failed Workflows" value={counts.failed_workflows} tone="danger" />
            <MetricTile label="Appointments" value={counts.appointments} />
            <MetricTile label="Pharmacies" value={counts.pharmacies} />
            <MetricTile label="Emails Logged/Sent" value={counts.emails_sent} icon={<Activity className="w-4 h-4" />} />
          </div>

          <div className="flex flex-wrap gap-3">
            <button onClick={handleRunAgent} disabled={agentBusy} className="hs-btn-primary disabled:opacity-55 cursor-pointer">
              {agentBusy ? <Loader2 className="w-4 h-4 animate-spin" /> : <Bot className="w-4 h-4" />}
              {agentBusy ? "Running Agent..." : "Run Agent Workflow"}
            </button>
            <button onClick={handleSendDue} disabled={Boolean(opsBusy)} className="hs-btn-teal disabled:opacity-55 cursor-pointer">
              {opsBusy === "due" ? <Loader2 className="w-4 h-4 animate-spin" /> : <Mail className="w-4 h-4" />}
              {opsBusy === "due" ? "Dispatching..." : "Dispatch due reminders"}
            </button>
            <button onClick={handleHeal} disabled={Boolean(opsBusy)} className="hs-btn-ghost disabled:opacity-55 cursor-pointer">
              <RefreshCw className={`w-4 h-4 ${opsBusy === "heal" ? "animate-spin" : ""}`} />
              {opsBusy === "heal" ? "Healing..." : "Run self-healing cycle"}
            </button>
          </div>

          <AdminLLMModeCard onNotify={notify} />

          {agentSteps && (
            <div className="hs-card p-5 border-[#99f6e4] bg-[#f0fdfa]/45">
              <h2 className="text-sm font-semibold text-[#0f172a] mb-3">Live Agent Workflow Verification</h2>
              <div className="grid gap-2 sm:grid-cols-2">
                {agentSteps.map((s, i) => (
                  <div key={i} className="flex items-start justify-between gap-3 rounded-lg bg-white border border-[#e2e8f0] p-3 text-xs">
                    <div>
                      <div className="font-semibold text-[#0f172a]">{s.step}</div>
                      <div className="text-[#475569] mt-0.5">{s.detail}</div>
                    </div>
                    <StatusBadge status={s.status} />
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="hs-card p-6">
            <h2 className="text-base font-semibold text-[#0f172a] mb-4">External Integration Status (Truthful)</h2>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {Object.entries(integrations).map(([key, info]) => (
                <div key={key} className="rounded-lg border border-[#e2e8f0] p-4 flex flex-col justify-between gap-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold uppercase text-[#334155]">{key.replace(/_/g, " ")}</span>
                    <StatusBadge status={info.mode} />
                  </div>
                  <div className="text-xs text-[#475569]">{info.detail}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {tab === "users" && (
        <div className="hs-card overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="border-b border-[#e2e8f0] bg-[#f1f5f9]/50 text-xs uppercase text-[#475569]">
              <tr>
                <th className="p-4">Name</th>
                <th className="p-4">Email</th>
                <th className="p-4">Role</th>
                <th className="p-4">Status</th>
                <th className="p-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.user_id} className="border-b border-[#f1f5f9]">
                  <td className="p-4 font-medium">{u.name}</td>
                  <td className="p-4 text-xs text-[#475569]">{u.email}</td>
                  <td className="p-4 capitalize">{u.role.replace("_", " ")}</td>
                  <td className="p-4"><StatusBadge status={u.status} /></td>
                  <td className="p-4 text-right">
                    <button onClick={() => toggleUserStatus(u.user_id, u.status)} className="hs-btn-ghost text-xs py-1 px-2.5">
                      {u.status === "active" ? "Suspend" : "Reactivate"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "tasks" && (
        <div className="hs-card overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="border-b border-[#e2e8f0] bg-[#f1f5f9]/50 text-xs uppercase text-[#475569]">
              <tr>
                <th className="p-4">Task ID</th>
                <th className="p-4">Type</th>
                <th className="p-4">Summary</th>
                <th className="p-4">Status</th>
                <th className="p-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody>
              {tasks.map((t) => (
                <tr key={t.task_id} className="border-b border-[#f1f5f9]">
                  <td className="p-4 font-mono text-xs">{t.task_id}</td>
                  <td className="p-4 text-xs">{t.type}</td>
                  <td className="p-4 text-xs">{t.summary}</td>
                  <td className="p-4"><StatusBadge status={t.status} /></td>
                  <td className="p-4 text-right">
                    {(t.status === "failed" || t.status === "escalated") && (
                      <button
                        disabled={Boolean(opsBusy)}
                        onClick={() => handleRetryTask(t.task_id)}
                        className="hs-btn-ghost text-xs py-1 px-2 disabled:opacity-55 cursor-pointer"
                      >
                        {opsBusy === `retry:${t.task_id}` ? "Retrying..." : "Retry"}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "audit" && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-3 justify-between">
            <input className="hs-input max-w-sm" placeholder="Filter audit log..." value={auditSearch} onChange={(e) => setAuditSearch(e.target.value)} />
            <button onClick={handleExportAudit} className="hs-btn-ghost"><Download className="w-4 h-4" /> Export CSV</button>
          </div>
          <div className="hs-card overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="border-b border-[#e2e8f0] bg-[#f1f5f9]/50 uppercase text-[#475569]">
                <tr>
                  <th className="p-3">Time</th>
                  <th className="p-3">Actor</th>
                  <th className="p-3">Action</th>
                  <th className="p-3">Entity</th>
                  <th className="p-3">Details</th>
                </tr>
              </thead>
              <tbody>
                {filteredAudit.map((a, i) => (
                  <tr key={i} className="border-b border-[#f1f5f9]">
                    <td className="p-3 font-mono whitespace-nowrap">{a.created_at}</td>
                    <td className="p-3 font-mono">{a.actor}</td>
                    <td className="p-3 font-semibold">{a.action}</td>
                    <td className="p-3 font-mono">{a.entity}</td>
                    <td className="p-3 text-[#475569]">{a.details}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "emails" && (
        <div className="space-y-6"><AdminEmailPanel />
        <div className="hs-card overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="border-b border-[#e2e8f0] bg-[#f1f5f9]/50 uppercase text-[#475569]">
              <tr>
                <th className="p-3">Time</th>
                <th className="p-3">Role</th>
                <th className="p-3">Recipient</th>
                <th className="p-3">Subject</th>
                <th className="p-3">Status</th>
              </tr>
            </thead>
            <tbody>
              {emails.map((e, i) => (
                <tr key={i} className="border-b border-[#f1f5f9]">
                  <td className="p-3 font-mono whitespace-nowrap">{e.created_at}</td>
                  <td className="p-3 capitalize">{e.sender_role}</td>
                  <td className="p-3">{e.recipient}</td>
                  <td className="p-3 font-medium">{e.subject}</td>
                  <td className="p-3"><StatusBadge status={e.delivery_status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div></div>
      )}

      {tab === "governance" && (
        <div className="space-y-6">
          <div className="hs-card overflow-x-auto">
            <div className="p-4 border-b border-[var(--border)] font-bold text-sm text-[var(--ink)]">
              Mailbox Registry (No Credentials Exposed)
            </div>
            <table className="w-full text-xs text-left">
              <thead className="bg-[var(--surface-muted)] uppercase text-[var(--muted)]">
                <tr>
                  <th className="p-3.5 whitespace-nowrap">ID</th>
                  <th className="p-3.5 whitespace-nowrap">Display Name</th>
                  <th className="p-3.5 whitespace-nowrap">Email</th>
                  <th className="p-3.5 whitespace-nowrap">Role</th>
                  <th className="p-3.5 whitespace-nowrap text-center">Self Policy</th>
                  <th className="p-3.5 whitespace-nowrap text-center">Status</th>
                </tr>
              </thead>
              <tbody>
                {mailboxes.map((mb) => (
                  <tr key={String(mb.mailbox_id)} className="border-t border-[var(--border)] hover:bg-[var(--surface-muted)]/35 transition-colors">
                    <td className="p-3.5 font-mono whitespace-nowrap text-[var(--ink)]">{mb.mailbox_id}</td>
                    <td className="p-3.5 font-medium whitespace-nowrap text-[var(--ink)]">{mb.display_name}</td>
                    <td className="p-3.5 font-mono whitespace-nowrap text-[var(--muted)]">{mb.email_address}</td>
                    <td className="p-3.5 capitalize whitespace-nowrap text-[var(--ink)]">{mb.role}</td>
                    <td className="p-3.5 text-center whitespace-nowrap"><StatusBadge status={String(mb.self_email_policy)} /></td>
                    <td className="p-3.5 text-center whitespace-nowrap"><StatusBadge status={mb.active ? "active" : "suspended"} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="hs-card overflow-x-auto">
            <div className="p-4 border-b border-[var(--border)] font-bold text-sm text-[var(--ink)]">
              Sender → Recipient Permission Matrix
            </div>
            <table className="w-full text-xs text-left">
              <thead className="bg-[var(--surface-muted)] uppercase text-[var(--muted)]">
                <tr>
                  <th className="p-3.5 w-32">Sender</th>
                  <th className="p-3.5 w-32">Recipient</th>
                  <th className="p-3.5">Constraint</th>
                  <th className="p-3.5 w-36 text-center">Rule</th>
                </tr>
              </thead>
              <tbody>
                {matrix.map((m) => {
                  const rowKey = `${m.sender_role}-${m.recipient_role}`;
                  const busy = matrixBusy === rowKey;
                  return (
                    <tr key={rowKey} className="border-t border-[var(--border)] hover:bg-[var(--surface-muted)]/35 transition-colors">
                      <td className="p-3.5 font-semibold capitalize whitespace-nowrap text-[var(--ink)]">{m.sender_role}</td>
                      <td className="p-3.5 capitalize whitespace-nowrap text-[var(--ink)]">{m.recipient_role}</td>
                      <td className="p-3.5 text-[var(--muted)]">{m.constraint_note}</td>
                      <td className="p-3.5 text-center whitespace-nowrap">
                        <button
                          type="button"
                          disabled={Boolean(matrixBusy)}
                          onClick={() => handleToggleMatrix(m.sender_role, m.recipient_role, m.allowed)}
                          className={`inline-flex items-center justify-center min-w-[92px] rounded-full border px-3 py-1 text-xs font-semibold transition-colors cursor-pointer disabled:opacity-55 ${
                            m.allowed
                              ? "border-[#2e8b67]/45 bg-[#2e8b67]/15 text-[#1f6a4d] dark:text-[#86e3be] hover:bg-[#2e8b67]/25"
                              : "border-[#c73e3a]/45 bg-[#c73e3a]/15 text-[#a62c2c] dark:text-[#fca5a5] hover:bg-[#c73e3a]/25"
                          }`}
                        >
                          {busy ? "Updating..." : m.allowed ? "Allowed" : "Blocked"}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <form onSubmit={handleTestPolicy} className="hs-card p-5 space-y-3">
              <div className="font-bold text-sm text-[var(--ink)]">Email Policy & Routing Test Console</div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <GlideSelect
                  options={SENDER_ROLE_OPTIONS}
                  value={testForm.sender_role}
                  onChange={(val) => setTestForm({ ...testForm, sender_role: val })}
                  ariaLabel="Sender role"
                  menuWidth={210}
                  size="md"
                  showTags
                />
                <input className="hs-input" placeholder="Recipient email" value={testForm.recipient} onChange={(e) => setTestForm({ ...testForm, recipient: e.target.value })} />
              </div>
              <input className="hs-input" placeholder="Subject" value={testForm.subject} onChange={(e) => setTestForm({ ...testForm, subject: e.target.value })} />
              <textarea className="hs-input" placeholder="Message body to test smart routing..." value={testForm.body} onChange={(e) => setTestForm({ ...testForm, body: e.target.value })} />
              <button type="submit" disabled={Boolean(opsBusy)} className="hs-btn-primary text-xs disabled:opacity-55 cursor-pointer">
                {opsBusy === "policy" ? <><Loader2 className="w-3.5 h-3.5 animate-spin" /> Testing...</> : "Test Policy & Routing"}
              </button>
              {testResult && (
                <pre className="rounded-lg bg-[#0b1120] text-[#cbd5e1] p-3 text-[11px] overflow-x-auto">{JSON.stringify(testResult, null, 2)}</pre>
              )}
            </form>

            <div className="hs-card p-5 space-y-3 max-h-[420px] overflow-y-auto">
              <div className="font-bold text-sm text-[var(--ink)]">Approved Email Templates ({templates.length})</div>
              {templates.map((tp) => (
                <div key={tp.template_key} className="rounded-lg border border-[var(--border)] bg-[var(--surface-muted)]/40 p-3 text-xs">
                  <div className="font-semibold text-[var(--ink)]">{tp.title} <span className="font-mono text-[var(--muted)]">({tp.template_key})</span></div>
                  <div className="text-[var(--muted)] mt-0.5">{tp.subject_template}</div>
                </div>
              ))}
              <div className="pt-2 border-t border-[var(--border)] font-bold text-xs text-[var(--ink)]">Recent Inbound Routing ({inboundLog.length})</div>
              {inboundLog.map((il, idx) => (
                <div key={idx} className="text-xs border-b border-[var(--border)] pb-1.5 text-[var(--ink)]">
                  <span className="font-mono text-[#2e8b67] dark:text-[#86e3be]">{il.ref_id}</span> • {il.sender_email} → <span className="font-semibold">{il.routed_role}</span> ({il.status})
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {tab === "verifications" && <AdminVerificationsPanel onNotify={notify} />}

      {tab === "inbox_voice" && (
        <AdminEmailAndVoicePanel
          onToast={(type, msg) => notify(msg, type === "error" ? "error" : "ok")}
        />
      )}

      {tab === "feedback" && (
        <AdminFeedbackPanel
          onToast={(type, msg) => notify(msg, type === "error" ? "error" : "ok")}
        />
      )}

      <Toast message={toast.msg} type={toast.type} onClose={() => setToast({ msg: "", type: "ok" })} />
    </PortalShell>
  );
}
