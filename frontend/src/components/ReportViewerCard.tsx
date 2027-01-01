"use client";

import React, { useEffect, useState } from "react";
import { Download, Eye, FileText, Loader2, Sparkles, X } from "lucide-react";
import { API_BASE, apiFetch, getToken } from "@/lib/api";
import { StatusBadge } from "@/components/PortalShell";

export interface ReportRecord {
  lab_id: string;
  patient_id: string;
  test_name: string;
  summary: string;
  patient_summary?: string;
  lab_verified?: number | boolean;
  file?: {
    file_id: string;
    original_name: string;
    mime_type: string;
    size_bytes: number;
    reviewed_by_doctor?: string;
    created_at?: string;
  } | null;
}

export default function ReportViewerCard({
  report,
  onSummaryGenerated,
  onNotify,
  extraActions,
}: {
  report: ReportRecord;
  onSummaryGenerated?: () => void;
  onNotify: (msg: string, type?: "ok" | "error") => void;
  extraActions?: React.ReactNode;
}) {
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewMime, setPreviewMime] = useState<string>("");
  const [busyAction, setBusyAction] = useState<"" | "view" | "download" | "summarize">("");
  const [localSummary, setLocalSummary] = useState<string>(report.patient_summary || "");

  useEffect(() => {
    setLocalSummary(report.patient_summary || "");
  }, [report.patient_summary]);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  async function fetchBlob(inline: boolean) {
    const token = getToken();
    const res = await fetch(
      `${API_BASE}/api/reports/${encodeURIComponent(report.lab_id)}/download${inline ? "?inline=true" : ""}`,
      { headers: token ? { Authorization: `Bearer ${token}` } : {} }
    );
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err?.detail || `Unable to open report (${res.status}).`);
    }
    const blob = await res.blob();
    return { blob, mime: res.headers.get("content-type") || report.file?.mime_type || "application/pdf" };
  }

  async function handleView() {
    if (busyAction) return;
    setBusyAction("view");
    try {
      const { blob, mime } = await fetchBlob(true);
      const url = URL.createObjectURL(blob);
      setPreviewMime(mime);
      setPreviewUrl(url);
    } catch (e) {
      onNotify(e instanceof Error ? e.message : "Failed to open report.", "error");
    } finally {
      setBusyAction("");
    }
  }

  async function handleDownload() {
    if (busyAction) return;
    setBusyAction("download");
    try {
      const { blob } = await fetchBlob(false);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = report.file?.original_name || `${report.lab_id}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (e) {
      onNotify(e instanceof Error ? e.message : "Download failed.", "error");
    } finally {
      setBusyAction("");
    }
  }

  async function handleGenerateSummary() {
    if (busyAction) return;
    setBusyAction("summarize");
    try {
      const res = await apiFetch<{ patient_summary: string }>(
        `/api/reports/${encodeURIComponent(report.lab_id)}/summarize`,
        { method: "POST" }
      );
      setLocalSummary(res.patient_summary || "");
      onNotify("Plain-language summary generated.");
      onSummaryGenerated?.();
    } catch (e) {
      onNotify(e instanceof Error ? e.message : "Summary generation failed.", "error");
    } finally {
      setBusyAction("");
    }
  }

  const closePreview = () => {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(null);
  };

  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/35 p-4 space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="text-sm font-semibold text-[var(--ink)] flex items-center gap-2">
            <FileText className="w-4 h-4 text-[var(--accent-green)] shrink-0" />
            <span>{report.test_name}</span>
            <span className="font-mono text-[11px] text-[var(--muted)]">({report.lab_id})</span>
          </div>
          <div className="text-xs text-[var(--muted)] mt-1">
            Patient: <span className="font-mono">{report.patient_id}</span> • {report.summary}
          </div>
          {report.file?.original_name && (
            <div className="text-[11px] text-[var(--muted)] mt-0.5">
              File: <span className="font-medium text-[var(--ink)]">{report.file.original_name}</span>
              {report.file.reviewed_by_doctor ? ` • Reviewed by ${report.file.reviewed_by_doctor}` : ""}
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge status={report.lab_verified ? "verified" : "pending"} />
          {report.file && (
            <>
              <button
                type="button"
                disabled={Boolean(busyAction)}
                onClick={handleView}
                className="hs-btn-secondary py-1.5 px-3 text-xs cursor-pointer disabled:opacity-55"
              >
                {busyAction === "view" ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Eye className="w-3.5 h-3.5" />}
                View Report
              </button>
              <button
                type="button"
                disabled={Boolean(busyAction)}
                onClick={handleDownload}
                className="hs-btn-ghost py-1.5 px-2.5 text-xs cursor-pointer disabled:opacity-55"
              >
                {busyAction === "download" ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Download className="w-3.5 h-3.5" />}
                Download
              </button>
            </>
          )}
          {extraActions}
        </div>
      </div>

      {/* Plain-Language Summary Section */}
      <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
          <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[var(--accent-green)]">
            <Sparkles className="w-3.5 h-3.5" /> Plain-Language Summary (Easy to Understand)
          </span>
          <button
            type="button"
            disabled={Boolean(busyAction)}
            onClick={handleGenerateSummary}
            className="text-[11px] font-semibold text-[var(--accent-navy)] dark:text-[#93c5fd] hover:underline cursor-pointer disabled:opacity-55"
          >
            {busyAction === "summarize" ? "Summarizing..." : localSummary ? "Refresh Summary" : "Generate Summary"}
          </button>
        </div>
        {localSummary ? (
          <p className="text-xs leading-relaxed text-[var(--ink)]/90 whitespace-pre-line">{localSummary}</p>
        ) : (
          <p className="text-xs text-[var(--muted)]">
            No plain-language summary generated yet. Click &ldquo;Generate Summary&rdquo; to translate this report into everyday terms.
          </p>
        )}
      </div>

      {/* Inline File Preview Modal */}
      {previewUrl && (
        <div
          className="fixed inset-0 z-[1050] flex items-center justify-center bg-slate-950/75 backdrop-blur-xs p-4"
          onClick={closePreview}
        >
          <div
            className="relative w-full max-w-4xl rounded-2xl border border-[var(--border)] bg-[var(--surface)] shadow-2xl overflow-hidden flex flex-col max-h-[90vh]"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between px-5 py-3.5 border-b border-[var(--border)]">
              <div>
                <h4 className="text-sm font-bold text-[var(--ink)]">{report.test_name} — Report Viewer</h4>
                <p className="text-[11px] text-[var(--muted)]">{report.file?.original_name}</p>
              </div>
              <div className="flex items-center gap-2">
                <button type="button" onClick={handleDownload} className="hs-btn-secondary py-1.5 px-3 text-xs cursor-pointer">
                  <Download className="w-3.5 h-3.5" /> Download
                </button>
                <button
                  type="button"
                  onClick={closePreview}
                  aria-label="Close report preview"
                  className="rounded-lg p-1.5 text-[var(--muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-muted)] cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
            </div>
            <div className="flex-1 bg-[var(--surface-muted)] overflow-auto min-h-[65vh] flex items-center justify-center p-3">
              {previewMime.startsWith("image/") ? (
                <img src={previewUrl} alt={report.test_name} className="max-h-[75vh] w-auto rounded-lg shadow" />
              ) : (
                <iframe
                  src={previewUrl}
                  title={`${report.test_name} PDF`}
                  className="w-full h-[75vh] rounded-lg border border-[var(--border)] bg-white"
                />
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
