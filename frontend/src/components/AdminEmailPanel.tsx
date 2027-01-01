"use client";

import { useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

type EmailMessage = {
  id: number; conversation_id: string; direction: string; sender: string;
  recipient: string; subject: string; body: string; received_at: string;
  status: string; verification: string; intent: string; summary: string;
  action_taken: string; error: string; attachments: string;
  review_note: string; reviewed_by: string;
};
const base = "/api/admin/email-governance";

export default function AdminEmailPanel() {
  const [items, setItems] = useState<EmailMessage[]>([]);
  const [status, setStatus] = useState("");
  const [selected, setSelected] = useState<EmailMessage | null>(null);
  const [history, setHistory] = useState<EmailMessage[]>([]);
  const [conversation, setConversation] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [before, setBefore] = useState(0);
  const load = useCallback(() =>
    apiFetch<{ items: EmailMessage[] }>(`${base}/messages?status=${encodeURIComponent(status)}&before_id=${before}`)
      .then(result => { setError(""); setItems(result.items); })
      .catch(err => { setError(err instanceof Error ? err.message : "Messages could not be loaded."); }),
  [status, before]);
  useEffect(() => { void load(); }, [load]);

  function open(message: EmailMessage) {
    setSelected(message); setHistory([]); setNote(message.review_note); setConversation(message.conversation_id); setError("");
  }
  useEffect(() => {
    let active = true;
    if (selected?.conversation_id) {
      apiFetch<{ items: EmailMessage[] }>(`${base}/conversations/${selected.conversation_id}`)
        .then(result => { if (active) setHistory(result.items); })
        .catch(err => { if (active) setError(err instanceof Error ? err.message : "Conversation could not be loaded."); });
    }
    return () => { active = false; };
  }, [selected?.conversation_id]);
  async function resolve(resolution: string) {
    if (!selected || busy) return;
    setBusy(true); setError("");
    try {
      await apiFetch(`${base}/messages/${selected.id}/resolve`, { method: "POST", body: JSON.stringify({ conversation_id: conversation, resolution, note }) });
      setSelected(null); await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Review could not be saved."); }
    finally { setBusy(false); }
  }
  return <section className="space-y-4" aria-label="Email communication management">
    <div className="flex flex-wrap items-center gap-3">
      <h2 className="font-semibold">Received emails & review queue</h2>
      <select aria-label="Filter processing status" className="hs-input max-w-xs" value={status} onChange={e => { setStatus(e.target.value); setBefore(0); }}>
        <option value="">All received messages</option>
        {["unmatched", "pending_review", "processed", "failed", "ignored", "reviewed", "dismissed"].map(s => <option key={s} value={s}>{s.replaceAll("_", " ")}</option>)}
      </select>
      <button className="hs-btn-ghost" onClick={() => void load()}>Refresh</button>
    </div>
    {error && <p role="alert" className="text-red-600">{error}</p>}
    <div className="hs-card overflow-x-auto"><table className="w-full text-left text-xs">
      <thead><tr>{["Received", "Sender", "Subject", "Conversation", "Verification", "Status", "Intent", "Review"].map(h => <th key={h} className="p-3">{h}</th>)}</tr></thead>
      <tbody>{items.map(m => <tr key={m.id} className="border-t border-[var(--border)]">
        <td className="p-3">{m.received_at}</td><td className="p-3">{m.sender || "Invalid sender"}</td>
        <td className="p-3">{m.subject}</td><td className="p-3">{m.conversation_id ? "Matched" : "Unmatched"}</td>
        <td className="p-3">{m.verification}</td><td className="p-3">{m.status}</td><td className="p-3">{m.intent || "Unclassified"}</td>
        <td className="p-3"><button className="hs-btn-ghost" onClick={() => open(m)}>Open</button></td>
      </tr>)}</tbody>
    </table>{!items.length && <p className="p-5 text-sm">No messages in this view.</p>}</div>
    <div className="flex gap-3"><button className="hs-btn-ghost" disabled={!before} onClick={() => setBefore(0)}>Newest messages</button>
      <button className="hs-btn-ghost" disabled={items.length < 50} onClick={() => setBefore(items[items.length - 1].id)}>Older messages</button></div>
    {selected && <div className="hs-card p-5 space-y-3">
      <div className="flex justify-between gap-3"><h3 className="font-semibold">{selected.subject}</h3><button className="hs-btn-ghost" onClick={() => setSelected(null)}>Close</button></div>
      <p className="text-sm">{selected.sender} → {selected.recipient}</p>
      <p className="text-sm">{selected.summary}</p>
      <pre className="whitespace-pre-wrap break-words text-sm">{selected.body}</pre>
      <p className="text-sm">Action: {selected.action_taken || "None"}. {selected.error}</p>
      <p className="text-xs">Attachments: {selected.attachments}</p>
      <label className="block text-sm">Conversation ID<input className="hs-input mt-1" value={conversation} onChange={e => setConversation(e.target.value)} /></label>
      <label className="block text-sm">Review note<textarea className="hs-input mt-1" value={note} maxLength={2000} onChange={e => setNote(e.target.value)} /></label>
      <p className="text-xs">Saving a review records your resolution. Consent changes require the verified patient workflow.</p>
      {selected.reviewed_by && <p className="text-xs">Reviewed by {selected.reviewed_by}</p>}
      <div className="flex gap-3"><button className="hs-btn-primary" disabled={busy || !note.trim()} onClick={() => void resolve("reviewed")}>Save review</button>
        <button className="hs-btn-ghost" disabled={busy || !note.trim()} onClick={() => void resolve("dismissed")}>Dismiss</button></div>
      <h4 className="font-semibold pt-3">Conversation history</h4>
      {history.map(m => <article key={m.id} className="border-t border-[var(--border)] py-3 space-y-1">
        <p className="text-xs">{m.direction} · {m.received_at} · {m.status}</p><p className="text-sm font-medium">{m.subject}</p>
        <pre className="whitespace-pre-wrap break-words text-xs">{m.body}</pre>
      </article>)}
    </div>}
  </section>;
}
