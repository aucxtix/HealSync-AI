"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Check, EyeOff, Loader2, RefreshCw, ShieldCheck, Star, X } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { MetricTile, StatusBadge } from "@/components/PortalShell";

interface AdminFeedbackRow {
  feedback_id: string;
  display_name: string;
  user_role: string;
  rating: number;
  category: string;
  message: string;
  contact_email: string;
  public_consent: boolean;
  status: string;
  admin_note: string;
  reviewed_by: string;
  reviewed_at: string;
  created_at: string;
}

interface FeedbackSummary {
  pending: number;
  approved: number;
  rejected: number;
  hidden: number;
  total: number;
}

export default function AdminFeedbackPanel({
  onToast,
}: {
  onToast: (type: "success" | "error" | "info", msg: string) => void;
}) {
  const [items, setItems] = useState<AdminFeedbackRow[]>([]);
  const [summary, setSummary] = useState<FeedbackSummary>({
    pending: 0,
    approved: 0,
    rejected: 0,
    hidden: 0,
    total: 0,
  });
  const [statusFilter, setStatusFilter] = useState("all");
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [notes, setNotes] = useState<Record<string, string>>({});

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const qs = statusFilter !== "all" ? `?status=${encodeURIComponent(statusFilter)}` : "";
      const res = await apiFetch<{ items: AdminFeedbackRow[]; summary: FeedbackSummary }>(
        `/api/admin/feedback${qs}`
      );
      setItems(res.items || []);
      setSummary(res.summary || { pending: 0, approved: 0, rejected: 0, hidden: 0, total: 0 });
    } catch (e) {
      onToast("error", (e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [statusFilter, onToast]);

  useEffect(() => {
    void load();
  }, [load]);

  const moderate = async (feedbackId: string, action: "approve" | "reject" | "hide") => {
    if (busyId) return;
    setBusyId(feedbackId);
    try {
      const res = await apiFetch<{ status: string }>(`/api/admin/feedback/${feedbackId}`, {
        method: "PATCH",
        body: JSON.stringify({
          action,
          admin_note: notes[feedbackId] || "",
        }),
      });
      onToast("success", `Feedback ${feedbackId} marked as ${res.status}.`);
      await load();
    } catch (e) {
      onToast("error", (e as Error).message);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        <MetricTile label="Total Submissions" value={summary.total} />
        <MetricTile label="Pending Review" value={summary.pending} />
        <MetricTile label="Publicly Approved" value={summary.approved} />
        <MetricTile label="Hidden" value={summary.hidden} />
        <MetricTile label="Rejected" value={summary.rejected} />
      </div>

      <div className="hs-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
          <div>
            <h2 className="text-base font-bold text-[var(--ink)] flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-[var(--accent-green)]" />
              Landing Page Feedback Moderation Queue
            </h2>
            <p className="text-xs text-[var(--muted)] mt-0.5">
              Only feedback with explicit author consent AND Admin approval appears on the public landing page.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {(["all", "pending", "approved", "hidden", "rejected"] as const).map((st) => (
              <button
                key={st}
                type="button"
                onClick={() => setStatusFilter(st)}
                className={`rounded-full border px-3 py-1 text-xs font-bold capitalize cursor-pointer ${
                  statusFilter === st
                    ? "border-[var(--accent-navy)] bg-[var(--accent-navy)] text-white"
                    : "border-[var(--border)] bg-[var(--surface-muted)] text-[var(--ink)]"
                }`}
              >
                {st}
              </button>
            ))}
            <button
              type="button"
              onClick={() => void load()}
              className="hs-btn-secondary py-1.5 px-3 text-xs cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
            </button>
          </div>
        </div>

        {loading ? (
          <div className="space-y-3">
            {[1, 2].map((i) => (
              <div key={i} className="h-24 rounded-xl bg-[var(--surface-muted)] animate-pulse" />
            ))}
          </div>
        ) : items.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-[var(--border)] p-8 text-center text-sm text-[var(--muted)]">
            No feedback submissions match the selected filter.
          </div>
        ) : (
          <div className="space-y-4">
            {items.map((item) => {
              const isBusy = busyId === item.feedback_id;
              return (
                <div
                  key={item.feedback_id}
                  className="rounded-2xl border border-[var(--border)] bg-[var(--surface-muted)]/45 p-5 space-y-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs text-[var(--muted)]">{item.feedback_id}</span>
                      <span className="text-sm font-bold text-[var(--ink)]">{item.display_name}</span>
                      <span className="rounded-full bg-[var(--surface)] border border-[var(--border)] px-2.5 py-0.5 text-[11px] font-semibold">
                        {item.user_role}
                      </span>
                      <span className="rounded-full bg-[var(--surface)] border border-[var(--border)] px-2.5 py-0.5 text-[11px]">
                        {item.category}
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="inline-flex items-center gap-1 text-xs font-bold text-[var(--accent-yellow)]">
                        <Star className="w-3.5 h-3.5 fill-current" /> {item.rating}/5
                      </span>
                      <StatusBadge status={item.status} />
                    </div>
                  </div>

                  <p className="text-sm text-[var(--ink)] leading-relaxed">{item.message}</p>

                  <div className="flex flex-wrap items-center gap-4 text-[11px] text-[var(--muted)]">
                    <span>
                      Public Consent:{" "}
                      <strong className={item.public_consent ? "text-[var(--accent-green)]" : "text-[var(--accent-coral)]"}>
                        {item.public_consent ? "Granted" : "Private Only"}
                      </strong>
                    </span>
                    {item.contact_email && <span>Contact: {item.contact_email}</span>}
                    <span>Submitted: {item.created_at}</span>
                    {item.reviewed_by && <span>Reviewed by: {item.reviewed_by}</span>}
                  </div>

                  <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-[var(--border)]">
                    <input
                      type="text"
                      value={notes[item.feedback_id] ?? item.admin_note ?? ""}
                      onChange={(e) => setNotes((p) => ({ ...p, [item.feedback_id]: e.target.value }))}
                      placeholder="Optional internal moderation note..."
                      className="hs-input flex-1 min-w-[200px] py-1.5 text-xs"
                    />
                    <button
                      type="button"
                      disabled={isBusy || !item.public_consent || item.status === "approved"}
                      title={
                        !item.public_consent
                          ? "Author did not grant public display consent"
                          : "Approve for public landing page display"
                      }
                      onClick={() => void moderate(item.feedback_id, "approve")}
                      className="hs-btn-primary py-1.5 px-3 text-xs disabled:opacity-50 cursor-pointer"
                    >
                      {isBusy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Check className="w-3.5 h-3.5" />}
                      Approve Public
                    </button>
                    <button
                      type="button"
                      disabled={isBusy || item.status === "hidden"}
                      onClick={() => void moderate(item.feedback_id, "hide")}
                      className="hs-btn-secondary py-1.5 px-3 text-xs disabled:opacity-50 cursor-pointer"
                    >
                      <EyeOff className="w-3.5 h-3.5" /> Hide
                    </button>
                    <button
                      type="button"
                      disabled={isBusy || item.status === "rejected"}
                      onClick={() => void moderate(item.feedback_id, "reject")}
                      className="hs-btn-secondary py-1.5 px-3 text-xs text-[var(--accent-coral)] disabled:opacity-50 cursor-pointer"
                    >
                      <X className="w-3.5 h-3.5" /> Reject
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
