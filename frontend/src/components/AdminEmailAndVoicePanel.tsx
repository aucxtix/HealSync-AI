"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  CheckCircle2,
  Loader2,
  MailCheck,
  MessageSquareText,
  RefreshCw,
  Trash2,
  Volume2,
  X,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { MetricTile, StatusBadge } from "@/components/PortalShell";

interface InboundEmailMsg {
  id: number;
  conversation_id: string;
  sender: string;
  recipient: string;
  subject: string;
  body: string;
  received_at: string;
  status: string;
  verification: string;
  intent: string;
  summary: string;
  action_taken: string;
  error: string;
  review_note: string;
  reviewed_by: string;
}

interface VoiceOverview {
  summary: {
    total_events: number;
    voice_sent_events: number;
    taken_events: number;
    help_requested_events: number;
    sarvam_chars_billed_approx: number;
    cache_hits: number;
    tts_failures: number;
    cached_assets: number;
  };
  events: Array<Record<string, string | number>>;
  usage: Array<Record<string, string | number>>;
}

export default function AdminEmailAndVoicePanel({
  onToast,
}: {
  onToast: (type: "ok" | "error", msg: string) => void;
}) {
  const [statusFilter, setStatusFilter] = useState("");
  const [messages, setMessages] = useState<InboundEmailMsg[]>([]);
  const [voiceData, setVoiceData] = useState<VoiceOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyKey, setBusyKey] = useState("");
  const [notes, setNotes] = useState<Record<number, string>>({});
  const [threadOpen, setThreadOpen] = useState<{
    conversation_id: string;
    items: InboundEmailMsg[];
  } | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
      const [msgRes, voiceRes] = await Promise.all([
        apiFetch<{ items: InboundEmailMsg[] }>(`/api/admin/email-governance/messages${qs}`),
        apiFetch<VoiceOverview>("/api/voice-reminders/admin/overview"),
      ]);
      setMessages(msgRes.items || []);
      setVoiceData(voiceRes);
    } catch (e) {
      onToast("error", e instanceof Error ? e.message : "Failed to load inbox/voice monitor.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, onToast]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleOpenThread(conversationId: string) {
    if (!conversationId || busyKey) return;
    setBusyKey(`thread:${conversationId}`);
    try {
      const res = await apiFetch<{ items: InboundEmailMsg[] }>(
        `/api/admin/email-governance/conversations/${encodeURIComponent(conversationId)}`
      );
      setThreadOpen({ conversation_id: conversationId, items: res.items || [] });
    } catch (e) {
      onToast("error", e instanceof Error ? e.message : "Failed to open thread.");
    } finally {
      setBusyKey("");
    }
  }

  async function handleResolve(messageId: number, resolution: "reviewed" | "dismissed") {
    const note = (notes[messageId] || "").trim();
    if (!note) {
      onToast("error", "Please enter a brief review note before resolving.");
      return;
    }
    if (busyKey) return;
    setBusyKey(`resolve:${messageId}`);
    try {
      await apiFetch(`/api/admin/email-governance/messages/${messageId}/resolve`, {
        method: "POST",
        body: JSON.stringify({ resolution, note }),
      });
      onToast("ok", `Message #${messageId} marked ${resolution}.`);
      await loadAll();
    } catch (e) {
      onToast("error", e instanceof Error ? e.message : "Resolution failed.");
    } finally {
      setBusyKey("");
    }
  }

  async function handleCleanupExpired() {
    if (busyKey) return;
    setBusyKey("cleanup");
    try {
      const res = await apiFetch<{ cleared_events: number }>("/api/voice-reminders/admin/cleanup-expired", {
        method: "POST",
      });
      onToast("ok", `Cleared ${res.cleared_events} expired voice reminder link(s).`);
      await loadAll();
    } catch (e) {
      onToast("error", e instanceof Error ? e.message : "Cleanup failed.");
    } finally {
      setBusyKey("");
    }
  }

  const counts = messages.reduce(
    (acc, m) => {
      acc.total += 1;
      acc[m.status] = (acc[m.status] || 0) + 1;
      return acc;
    },
    { total: 0 } as Record<string, number>
  );

  return (
    <div className="space-y-6">
      {/* Two-Way Inbound Email Review Queue */}
      <div className="hs-card p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-bold text-[var(--ink)] flex items-center gap-2">
              <MailCheck className="w-4 h-4 text-[var(--accent-green)]" />
              Two-Way Email Conversations &amp; Inbound Review Queue
            </h2>
            <p className="text-xs text-[var(--muted)] mt-0.5">
              Verified replies match threads automatically; unverified, unmatched, or ambiguous emails require Admin review.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {["", "pending_review", "unmatched", "processed", "failed", "ignored"].map((st) => (
              <button
                key={st || "all"}
                type="button"
                onClick={() => setStatusFilter(st)}
                className={`rounded-full border px-3 py-1 text-[11px] font-bold capitalize cursor-pointer ${
                  statusFilter === st
                    ? "border-[var(--accent-navy)] bg-[var(--accent-navy)] text-white"
                    : "border-[var(--border)] bg-[var(--surface-muted)] text-[var(--ink)]"
                }`}
              >
                {(st || "all").replace(/_/g, " ")}
              </button>
            ))}
            <button type="button" onClick={() => void loadAll()} className="hs-btn-secondary py-1 px-3 text-xs cursor-pointer">
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
          <MetricTile label="Visible Messages" value={counts.total || 0} />
          <MetricTile label="Pending Review" value={counts.pending_review || 0} />
          <MetricTile label="Unmatched" value={counts.unmatched || 0} />
          <MetricTile label="Processed" value={counts.processed || 0} tone="teal" />
          <MetricTile label="Failed" value={counts.failed || 0} tone="danger" />
        </div>

        {loading ? (
          <div className="h-24 rounded-xl bg-[var(--surface-muted)] animate-pulse" />
        ) : messages.length === 0 ? (
          <div className="rounded-xl border border-dashed border-[var(--border)] p-6 text-center text-sm text-[var(--muted)]">
            No inbound email messages match this filter.
          </div>
        ) : (
          <div className="space-y-3">
            {messages.map((m) => (
              <div key={m.id} className="rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/40 p-4 space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <span className="font-mono text-[var(--muted)]">#{m.id}</span>
                    <span className="font-bold text-[var(--ink)]">{m.sender}</span>
                    <StatusBadge status={m.verification} />
                    <StatusBadge status={m.status} />
                    {m.intent && (
                      <span className="rounded-full border border-[var(--border)] bg-[var(--surface)] px-2.5 py-0.5 text-[10px] font-bold uppercase text-[var(--accent-navy)] dark:text-[#93c5fd]">
                        {m.intent.replace(/_/g, " ")}
                      </span>
                    )}
                  </div>
                  {m.conversation_id && (
                    <button
                      type="button"
                      disabled={Boolean(busyKey)}
                      onClick={() => handleOpenThread(m.conversation_id)}
                      className="hs-btn-ghost py-1 px-2.5 text-xs cursor-pointer disabled:opacity-55"
                    >
                      <MessageSquareText className="w-3.5 h-3.5" /> View Thread
                    </button>
                  )}
                </div>
                <div className="text-sm font-semibold text-[var(--ink)]">{m.subject}</div>
                <p className="text-xs text-[var(--muted)] whitespace-pre-wrap line-clamp-3">{m.body}</p>
                {m.summary && <p className="text-xs text-[var(--accent-green)] font-medium">Summary: {m.summary}</p>}
                {m.error && <p className="text-xs text-[#c74747]">Notice: {m.error}</p>}
                <div className="text-[11px] text-[var(--muted)]">
                  Received: {m.received_at} • Action: {m.action_taken || "none"}
                  {m.reviewed_by ? ` • Reviewed by ${m.reviewed_by}` : ""}
                </div>
                {["pending_review", "unmatched", "failed"].includes(m.status) && (
                  <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-[var(--border)]">
                    <input
                      className="hs-input flex-1 min-w-[200px] py-1.5 text-xs"
                      placeholder="Review note (required)..."
                      value={notes[m.id] || ""}
                      onChange={(e) => setNotes((p) => ({ ...p, [m.id]: e.target.value }))}
                    />
                    <button
                      type="button"
                      disabled={Boolean(busyKey)}
                      onClick={() => handleResolve(m.id, "reviewed")}
                      className="hs-btn-primary py-1.5 px-3 text-xs cursor-pointer disabled:opacity-55"
                    >
                      {busyKey === `resolve:${m.id}` ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <CheckCircle2 className="w-3.5 h-3.5" />}
                      Mark Reviewed
                    </button>
                    <button
                      type="button"
                      disabled={Boolean(busyKey)}
                      onClick={() => handleResolve(m.id, "dismissed")}
                      className="hs-btn-secondary py-1.5 px-3 text-xs cursor-pointer disabled:opacity-55"
                    >
                      Dismiss
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Cost-Efficient Email Voice Reminder & TTS Usage Monitor */}
      {voiceData && (
        <div className="hs-card p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-bold text-[var(--ink)] flex items-center gap-2">
                <Volume2 className="w-4 h-4 text-[var(--accent-navy)]" />
                Email Voice Reminders &amp; Sarvam TTS Cost Monitor
              </h2>
              <p className="text-xs text-[var(--muted)] mt-0.5">
                Triggers personalized audio email strictly after 2 consecutive Not Taken responses with SHA-256 caching and zero automated phone calls.
              </p>
            </div>
            <button
              type="button"
              disabled={Boolean(busyKey)}
              onClick={handleCleanupExpired}
              className="hs-btn-secondary py-1.5 px-3 text-xs cursor-pointer disabled:opacity-55"
            >
              {busyKey === "cleanup" ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Trash2 className="w-3.5 h-3.5" />}
              Clean Expired Links
            </button>
          </div>

          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <MetricTile label="Voice Reminders Sent" value={voiceData.summary.voice_sent_events} />
            <MetricTile label="Taken / Stopped" value={voiceData.summary.taken_events} tone="teal" />
            <MetricTile label="Cache Hits (Saved API Calls)" value={voiceData.summary.cache_hits} tone="teal" />
            <MetricTile
              label="Sarvam Chars (Approx.)"
              value={voiceData.summary.sarvam_chars_billed_approx}
              hint={`${voiceData.summary.tts_failures} failure(s) • ${voiceData.summary.cached_assets} cached`}
            />
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-[var(--surface-muted)] uppercase text-[var(--muted)]">
                <tr>
                  <th className="p-3">Event</th>
                  <th className="p-3">Patient</th>
                  <th className="p-3">Medicine</th>
                  <th className="p-3">Missed</th>
                  <th className="p-3">TTS Provider</th>
                  <th className="p-3">Status</th>
                </tr>
              </thead>
              <tbody>
                {voiceData.events.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="p-4 text-center text-[var(--muted)]">
                      No voice reminder events recorded yet.
                    </td>
                  </tr>
                ) : (
                  voiceData.events.map((ev) => (
                    <tr key={String(ev.event_id)} className="border-t border-[var(--border)]">
                      <td className="p-3 font-mono">{String(ev.event_id)}</td>
                      <td className="p-3 font-mono">{String(ev.patient_id)}</td>
                      <td className="p-3 font-medium">{String(ev.medicine)}</td>
                      <td className="p-3">{String(ev.consecutive_missed)}/{String(ev.threshold)}</td>
                      <td className="p-3">
                        {String(ev.tts_provider || "—")}
                        {Number(ev.tts_cache_hit) === 1 ? " (cache)" : ""}
                      </td>
                      <td className="p-3"><StatusBadge status={String(ev.status)} /></td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Conversation Thread Modal */}
      {threadOpen && (
        <div
          className="fixed inset-0 z-[1050] flex items-center justify-center bg-slate-950/75 p-4"
          onClick={() => setThreadOpen(null)}
        >
          <div
            className="w-full max-w-2xl max-h-[85vh] overflow-y-auto rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6 space-y-4"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-[var(--border)] pb-3">
              <div>
                <h3 className="text-sm font-bold text-[var(--ink)]">Conversation Thread</h3>
                <p className="font-mono text-xs text-[var(--muted)]">{threadOpen.conversation_id}</p>
              </div>
              <button type="button" onClick={() => setThreadOpen(null)} className="p-1.5 rounded-lg hover:bg-[var(--surface-muted)] cursor-pointer">
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="space-y-3">
              {threadOpen.items.map((it) => (
                <div key={it.id} className="rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/50 p-3.5 text-xs space-y-1">
                  <div className="flex justify-between font-bold text-[var(--ink)]">
                    <span>{it.sender} → {it.recipient}</span>
                    <StatusBadge status={it.status} />
                  </div>
                  <div className="font-semibold">{it.subject}</div>
                  <div className="whitespace-pre-wrap text-[var(--muted)]">{it.body}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
