"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { Bell, CheckCircle2, Loader2, ShieldCheck, XCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { StatusBadge } from "@/components/PortalShell";
import GlideSelect from "@/components/GlideSelect";

const ENTITY_TYPE_OPTIONS = [
  { value: "doctor", label: "Doctor", tag: "Clinical" },
  { value: "pharmacy", label: "Pharmacy", tag: "Fulfilment" },
];

interface ConsentRow {
  rx_id: string;
  patient_id: string;
  doctor_id: string;
  medicines_summary: string;
  decision: string;
  matched_pharmacy_id: string;
  order_status: string;
  decided_at: string;
  expires_at: string;
}

interface ReminderRow {
  reminder_id: string;
  medicine: string;
  response: string;
  note: string;
  responded_at: string;
}

export function PatientConsentAndReminders({ onNotify }: { onNotify: (msg: string, type?: "ok" | "error") => void }) {
  const [consents, setConsents] = useState<ConsentRow[]>([]);
  const [history, setHistory] = useState<ReminderRow[]>([]);
  const [busyId, setBusyId] = useState("");
  const lockRef = useRef(false);
  const [selectedMed, setSelectedMed] = useState("Metformin 500mg (Evening)");

  const load = useCallback(async () => {
    try {
      const [c, h] = await Promise.all([
        apiFetch<{ items: ConsentRow[] }>("/api/continuity/consent"),
        apiFetch<{ items: ReminderRow[] }>("/api/continuity/reminders/history"),
      ]);
      setConsents(c.items);
      setHistory(h.items);
    } catch {
      // ignore if empty
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function decideConsent(rxId: string, decision: "approve" | "deny") {
    if (lockRef.current || busyId) return;
    lockRef.current = true;
    setBusyId(`${rxId}-${decision}`);
    try {
      const res = await apiFetch<{ decision: string; matched_pharmacy_id: string; order_status: string }>(
        `/api/continuity/consent/${rxId}/respond`,
        { method: "POST", body: JSON.stringify({ decision }) }
      );
      onNotify(
        decision === "approve"
          ? `Approved! Matched pharmacy: ${res.matched_pharmacy_id || "awaiting stock"} (${res.order_status}).`
          : `Declined. Prescription ${rxId} stays private in your account.`
      );
      await load();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Failed to save decision.", "error");
    } finally {
      lockRef.current = false;
      setBusyId("");
    }
  }

  async function sendReminderResponse(response: "Taken" | "Not Taken" | "Remind Me Later" | "Need Help") {
    if (lockRef.current || busyId) return;
    lockRef.current = true;
    setBusyId(response);
    try {
      await apiFetch("/api/continuity/reminders/respond", {
        method: "POST",
        body: JSON.stringify({ medicine: selectedMed, response }),
      });
      onNotify(`Reminder recorded: ${selectedMed} → ${response}`);
      await load();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Could not record response.", "error");
    } finally {
      lockRef.current = false;
      setBusyId("");
    }
  }

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      {/* Pharmacy Consent Workflow */}
      <div className="hs-card p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold text-[var(--ink)] flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-[#2e8b67]" />
            Pharmacy Fulfilment Consent
          </h3>
          <span className="text-[11px] font-medium text-[var(--muted)]">{consents.length} record(s)</span>
        </div>
        <p className="text-xs text-[var(--muted)]">
          Prescriptions are never shared with pharmacies until you explicitly choose <strong>APPROVE</strong>.
        </p>

        {consents.length === 0 ? (
          <div className="rounded-xl border border-dashed border-[var(--border)] p-5 text-xs text-[var(--muted)] text-center">
            No pending pharmacy consent requests right now.
          </div>
        ) : (
          <div className="space-y-3">
            {consents.map((c) => (
              <div key={c.rx_id} className="rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/50 p-4 space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-bold text-[var(--ink)]">{c.rx_id}</span>
                  <StatusBadge status={c.decision === "pending" ? "pending" : c.order_status} />
                </div>
                <div className="text-xs text-[var(--ink)]">{c.medicines_summary}</div>
                {c.decision === "pending" ? (
                  <div className="flex flex-wrap gap-2 pt-1">
                    <button
                      disabled={Boolean(busyId)}
                      onClick={() => decideConsent(c.rx_id, "approve")}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-[#2e8b67] px-3 py-1.5 text-xs font-semibold text-white hover:opacity-90 cursor-pointer disabled:opacity-50"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" /> APPROVE
                    </button>
                    <button
                      disabled={Boolean(busyId)}
                      onClick={() => decideConsent(c.rx_id, "deny")}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-[#c73e3a]/40 bg-[#c73e3a]/10 px-3 py-1.5 text-xs font-semibold text-[#c73e3a] dark:text-[#fca5a5] hover:bg-[#c73e3a]/20 cursor-pointer disabled:opacity-50"
                    >
                      <XCircle className="h-3.5 w-3.5" /> DENY
                    </button>
                  </div>
                ) : (
                  <div className="text-[11px] text-[var(--muted)]">
                    Decision: <strong className="capitalize text-[var(--ink)]">{c.decision}</strong>
                    {c.matched_pharmacy_id ? ` • Matched: ${c.matched_pharmacy_id}` : ""}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Smart Reminder 4-Option Panel */}
      <div className="hs-card p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold text-[var(--ink)] flex items-center gap-2">
            <Bell className="h-4 w-4 text-[#e05a47]" />
            Smart Medication Reminder
          </h3>
          <span className="text-[11px] font-medium text-[var(--muted)]">{history.length} logged</span>
        </div>

        <input
          className="hs-input text-xs"
          value={selectedMed}
          onChange={(e) => setSelectedMed(e.target.value)}
          placeholder="Medicine & schedule"
        />

        <div className="grid grid-cols-2 gap-2">
          {(["Taken", "Not Taken", "Remind Me Later", "Need Help"] as const).map((opt) => (
            <button
              key={opt}
              disabled={Boolean(busyId)}
              onClick={() => sendReminderResponse(opt)}
              className={`rounded-xl border px-3 py-2 text-xs font-semibold transition-colors cursor-pointer disabled:opacity-50 ${
                opt === "Taken"
                  ? "border-[#2e8b67]/40 bg-[#2e8b67]/12 text-[#1f6a4d] dark:text-[#86e3be] hover:bg-[#2e8b67]/20"
                  : opt === "Need Help"
                  ? "border-[#e05a47]/40 bg-[#e05a47]/12 text-[#c44533] dark:text-[#fca5a5] hover:bg-[#e05a47]/20"
                  : "border-[var(--border)] bg-[var(--surface-muted)]/60 text-[var(--ink)] hover:border-[#1b3b6f]"
              }`}
            >
              {busyId === opt ? (
                <span className="inline-flex items-center justify-center gap-1.5">
                  <Loader2 className="h-3.5 w-3.5 animate-spin" /> Saving...
                </span>
              ) : (
                opt
              )}
            </button>
          ))}
        </div>

        {history.length > 0 && (
          <div className="space-y-1.5 pt-2 border-t border-[var(--border)] max-h-40 overflow-y-auto">
            {history.slice(0, 5).map((h) => (
              <div key={h.reminder_id} className="flex items-center justify-between text-[11px] gap-2">
                <span className="truncate text-[var(--ink)]">{h.medicine}</span>
                <span className="shrink-0 font-semibold text-[#1b3b6f] dark:text-[#93c5fd]">{h.response}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

interface VerificationRow {
  entity_type: string;
  entity_id: string;
  display_name: string;
  status: string;
  credentials_ref: string;
  interview_date: string;
  interview_notes: string;
  verified_by: string;
  updated_at: string;
}

export function AdminVerificationsPanel({ onNotify }: { onNotify: (msg: string, type?: "ok" | "error") => void }) {
  const [items, setItems] = useState<VerificationRow[]>([]);
  const [form, setForm] = useState({
    entity_type: "doctor",
    entity_id: "",
    display_name: "",
    credentials_ref: "",
    interview_notes: "",
  });
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<{ items: VerificationRow[] }>("/api/continuity/verifications");
      setItems(res.items);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function handleApprove(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await apiFetch("/api/continuity/verifications/approve", {
        method: "POST",
        body: JSON.stringify(form),
      });
      onNotify(`Verified & activated ${form.entity_type} ${form.entity_id}.`);
      setForm({ ...form, entity_id: "", display_name: "", credentials_ref: "", interview_notes: "" });
      load();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Approval failed.", "error");
    } finally {
      setBusy(false);
    }
  }

  async function handleDeactivate(row: VerificationRow) {
    try {
      await apiFetch("/api/continuity/verifications/deactivate", {
        method: "POST",
        body: JSON.stringify({
          entity_type: row.entity_type,
          entity_id: row.entity_id,
          interview_notes: "Deactivated by Admin from verification panel.",
        }),
      });
      onNotify(`Deactivated ${row.entity_type} ${row.entity_id}.`);
      load();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Deactivation failed.", "error");
    }
  }

  return (
    <div className="space-y-6">
      <form onSubmit={handleApprove} className="hs-card p-6 space-y-4">
        <h2 className="text-base font-bold text-[var(--ink)]">Physical Verification & Interview Onboarding</h2>
        <p className="text-xs text-[var(--muted)]">
          Mandatory physical credential check and in-person interview notes are required before activating any doctor or pharmacy.
        </p>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <GlideSelect
            options={ENTITY_TYPE_OPTIONS}
            value={form.entity_type}
            onChange={(val) => setForm({ ...form, entity_type: val })}
            ariaLabel="Entity type"
            menuWidth={210}
            size="md"
            showTags
          />
          <input className="hs-input" required placeholder="ID (e.g. D005 or PH002)" value={form.entity_id} onChange={(e) => setForm({ ...form, entity_id: e.target.value })} />
          <input className="hs-input" required placeholder="Display Name" value={form.display_name} onChange={(e) => setForm({ ...form, display_name: e.target.value })} />
          <input className="hs-input" required placeholder="Registration / License Ref" value={form.credentials_ref} onChange={(e) => setForm({ ...form, credentials_ref: e.target.value })} />
        </div>
        <textarea className="hs-input" required placeholder="In-person interview & physical verification notes..." value={form.interview_notes} onChange={(e) => setForm({ ...form, interview_notes: e.target.value })} />
        <button type="submit" disabled={busy} className="hs-btn-primary text-xs">
          {busy ? "Approving..." : "Verify & Activate Account"}
        </button>
      </form>

      <div className="hs-card overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[var(--border)] bg-[var(--surface-muted)] uppercase text-[var(--muted)]">
            <tr>
              <th className="p-3.5">Type</th>
              <th className="p-3.5">ID / Name</th>
              <th className="p-3.5">License Ref</th>
              <th className="p-3.5">Interview Notes</th>
              <th className="p-3.5">Status</th>
              <th className="p-3.5">Action</th>
            </tr>
          </thead>
          <tbody>
            {items.map((r) => (
              <tr key={`${r.entity_type}-${r.entity_id}`} className="border-b border-[var(--border)]">
                <td className="p-3.5 capitalize font-semibold">{r.entity_type}</td>
                <td className="p-3.5">
                  <div className="font-semibold text-[var(--ink)]">{r.display_name}</div>
                  <div className="font-mono text-[10px] text-[var(--muted)]">{r.entity_id}</div>
                </td>
                <td className="p-3.5 font-mono">{r.credentials_ref}</td>
                <td className="p-3.5 text-[var(--muted)] max-w-xs">{r.interview_notes}</td>
                <td className="p-3.5"><StatusBadge status={r.status === "approved" ? "verified" : "suspended"} /></td>
                <td className="p-3.5">
                  {r.status === "approved" && (
                    <button onClick={() => handleDeactivate(r)} className="text-xs font-semibold text-[#c73e3a] hover:underline cursor-pointer">
                      Deactivate
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

interface LLMModeState {
  mode: "online" | "local";
  base_url: string;
  model: string;
  has_online_key: boolean;
  ollama_installed: boolean;
  ollama_running: boolean;
  ollama_models: string[];
  install_command: string;
}

export function AdminLLMModeCard({ onNotify }: { onNotify: (msg: string, type?: "ok" | "error") => void }) {
  const [state, setState] = useState<LLMModeState | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<LLMModeState>("/api/admin/llm-mode");
      setState(res);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function switchMode(mode: "online" | "local", model?: string) {
    if (busy) return;
    setBusy(true);
    try {
      const res = await apiFetch<{ mode: string; model: string; warning?: string }>("/api/admin/llm-mode", {
        method: "POST",
        body: JSON.stringify({ mode, model: model || "" }),
      });
      if (res.warning) {
        onNotify(`Switched to ${res.mode} (${res.model}) — ${res.warning}`, "error");
      } else {
        onNotify(`AI engine switched to ${res.mode.toUpperCase()} (${res.model}) & warmed up.`);
      }
      await load();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Failed to switch LLM mode.", "error");
    } finally {
      setBusy(false);
    }
  }

  if (!state) return null;

  const modelOptions = state.ollama_models.map((m) => ({
    value: m,
    label: m,
    tag: m.includes("7b") || m.includes("8b") ? "Smart" : "Fast",
  }));

  return (
    <div className="hs-card p-5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-bold text-[var(--ink)]">AI Model Runtime Mode</h2>
          <p className="text-xs text-[var(--muted)] mt-0.5">
            Active: <strong className="uppercase text-[var(--ink)]">{state.mode}</strong> • Model:{" "}
            <span className="font-mono text-[var(--ink)]">{state.model}</span>
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {state.mode === "local" && modelOptions.length > 1 && (
            <div className="w-44">
              <GlideSelect
                size="sm"
                options={modelOptions}
                value={state.model}
                onChange={(val) => switchMode("local", val)}
                ariaLabel="Local Ollama model"
                menuWidth={200}
                disabled={busy}
                showTags
              />
            </div>
          )}
          <button
            type="button"
            disabled={busy || state.mode === "online"}
            onClick={() => switchMode("online")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold border transition-colors cursor-pointer disabled:opacity-60 ${
              state.mode === "online"
                ? "bg-[#1b3b6f] text-white border-[#1b3b6f]"
                : "bg-[var(--surface)] text-[var(--ink)] border-[var(--border)] hover:border-[#1b3b6f]"
            }`}
          >
            {busy && state.mode !== "online" && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            Online (API Key)
          </button>
          <button
            type="button"
            disabled={busy || state.mode === "local"}
            onClick={() => switchMode("local")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold border transition-colors cursor-pointer disabled:opacity-60 ${
              state.mode === "local"
                ? "bg-[#2e8b67] text-white border-[#2e8b67]"
                : "bg-[var(--surface)] text-[var(--ink)] border-[var(--border)] hover:border-[#2e8b67]"
            }`}
          >
            {busy && state.mode !== "local" && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            {busy && state.mode !== "local" ? "Starting Ollama..." : "Local (Ollama)"}
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-4 text-[11px] text-[var(--muted)] border-t border-[var(--border)] pt-2.5">
        <span>API Key: <strong className="text-[var(--ink)]">{state.has_online_key ? "Configured" : "Missing"}</strong></span>
        <span>Ollama Installed: <strong className="text-[var(--ink)]">{state.ollama_installed ? "Yes" : "No"}</strong></span>
        <span>Ollama Running: <strong className="text-[var(--ink)]">{state.ollama_running ? "Yes" : "No"}</strong></span>
        {state.ollama_models.length > 0 && (
          <span>Local Models: <strong className="font-mono text-[var(--ink)]">{state.ollama_models.join(", ")}</strong></span>
        )}
      </div>

      {!state.ollama_running && (
        <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-muted)] px-3 py-2 text-[11px] font-mono text-[var(--ink)] overflow-x-auto">
          {state.install_command}
        </div>
      )}
    </div>
  );
}
