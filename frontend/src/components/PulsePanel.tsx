"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Bell, CheckCircle2, ClipboardList, X } from "lucide-react";
import { AuthUser, apiFetch } from "@/lib/api";

interface PulseAlert {
  alert_id: string;
  priority: "CRITICAL" | "HIGH" | "MEDIUM" | "INFORMATIONAL";
  title: string;
  why: string;
  responsible: string;
  status: string;
  next_action: string;
  acknowledged: boolean;
}

interface PassportEvent {
  id: string;
  timestamp: string;
  event_type: string;
  title: string;
  responsible: string;
  status: string;
  detail: string;
  next_action: string;
}

function PriorityBadge({ priority }: { priority: string }) {
  const map: Record<string, string> = {
    CRITICAL: "bg-[#c74747]/15 text-[#c74747] border-[#c74747]/35",
    HIGH: "bg-[#d69b42]/15 text-[#b45309] border-[#d69b42]/35",
    MEDIUM: "bg-[#477da8]/15 text-[#477da8] border-[#477da8]/35",
    INFORMATIONAL: "bg-[#4c8a7b]/15 text-[#1d5147] border-[#4c8a7b]/35",
  };
  return (
    <span className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-bold uppercase ${map[priority] || map.INFORMATIONAL}`}>
      {priority}
    </span>
  );
}

export function PulseControls({ user }: { user: AuthUser }) {
  const [pulseOpen, setPulseOpen] = useState(false);
  const [passportOpen, setPassportOpen] = useState(false);
  const [alerts, setAlerts] = useState<PulseAlert[]>([]);
  const [unread, setUnread] = useState(0);
  const [passport, setPassport] = useState<PassportEvent[]>([]);
  const [filter, setFilter] = useState("");

  const loadPulse = useCallback(async () => {
    try {
      const res = await apiFetch<{ unread_count: number; items: PulseAlert[] }>("/api/pulse/alerts");
      setAlerts(res.items);
      setUnread(res.unread_count);
    } catch {
      // ignore quietly on unauth
    }
  }, []);

  useEffect(() => {
    loadPulse();
  }, [loadPulse]);

  async function handleAck(alertId: string) {
    try {
      await apiFetch(`/api/pulse/alerts/${alertId}/acknowledge`, { method: "POST" });
      loadPulse();
    } catch {
      // ignore
    }
  }

  async function openPassport() {
    setPassportOpen(true);
    const pid = user.role === "patient" ? user.linked_entity_id : "P001";
    try {
      const res = await apiFetch<{ items: PassportEvent[] }>(`/api/pulse/passport/${pid}`);
      setPassport(res.items);
    } catch {
      setPassport([]);
    }
  }

  const canViewPassport = ["patient", "doctor", "admin"].includes(user.role);
  const filteredPassport = filter ? passport.filter((e) => e.event_type === filter) : passport;

  return (
    <>
      <div className="flex items-center gap-1.5">
        {canViewPassport && (
          <button
            type="button"
            onClick={openPassport}
            title="Continuity Passport"
            className="hidden sm:inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5 text-xs font-semibold text-[var(--ink)] hover:bg-[var(--surface-muted)] cursor-pointer"
          >
            <ClipboardList className="h-3.5 w-3.5 text-[#4c8a7b]" />
            Passport
          </button>
        )}
        <button
          type="button"
          onClick={() => {
            setPulseOpen(true);
            loadPulse();
          }}
          aria-label="Open HealSync Pulse alerts"
          className="relative inline-flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--border)] bg-[var(--surface)] text-[var(--ink)] hover:bg-[var(--surface-muted)] cursor-pointer"
        >
          <Bell className="h-4 w-4" />
          {unread > 0 && (
            <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-[#c74747] px-1 text-[10px] font-bold text-white">
              {unread}
            </span>
          )}
        </button>
      </div>

      {/* HealSync Pulse Drawer */}
      {pulseOpen && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <div className="fixed inset-0 bg-black/40" onClick={() => setPulseOpen(false)} />
          <div className="relative z-10 flex h-full w-full max-w-md flex-col bg-[var(--surface)] border-l border-[var(--border)] shadow-2xl">
            <div className="flex items-center justify-between border-b border-[var(--border)] p-5">
              <div>
                <h2 className="text-base font-bold text-[var(--ink)]">HealSync Pulse</h2>
                <p className="text-xs text-[var(--muted)]">{unread} unread priority alert(s) • Care gaps & escalations</p>
              </div>
              <button onClick={() => setPulseOpen(false)} aria-label="Close Pulse" className="text-[var(--muted)] hover:text-[var(--ink)] cursor-pointer">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto p-4 space-y-3">
              {alerts.length === 0 ? (
                <div className="flex flex-col items-center justify-center py-12 text-center text-sm text-[var(--muted)]">
                  <CheckCircle2 className="h-8 w-8 text-[#38866b] mb-2" />
                  No active care gaps or alerts.
                </div>
              ) : (
                alerts.map((a) => (
                  <div
                    key={a.alert_id}
                    className={`rounded-xl border p-4 space-y-2 ${a.priority === "CRITICAL" ? "border-[#c74747]/40 bg-[#c74747]/5" : "border-[var(--border)] bg-[var(--surface-muted)]/40"}`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <PriorityBadge priority={a.priority} />
                      {a.acknowledged ? (
                        <span className="text-[11px] font-medium text-[#38866b]">Acknowledged</span>
                      ) : (
                        <button onClick={() => handleAck(a.alert_id)} className="text-[11px] font-semibold text-[#1d5147] hover:underline cursor-pointer">
                          Acknowledge
                        </button>
                      )}
                    </div>
                    <div className="text-sm font-semibold text-[var(--ink)] flex items-start gap-1.5">
                      {a.priority === "CRITICAL" && <AlertTriangle className="h-4 w-4 text-[#c74747] shrink-0 mt-0.5" />}
                      <span>{a.title}</span>
                    </div>
                    <p className="text-xs text-[var(--muted)]">{a.why}</p>
                    <div className="text-[11px] text-[var(--ink)] pt-1 border-t border-[var(--border)]">
                      <span className="font-semibold">Next:</span> {a.next_action} • <span className="capitalize text-[var(--muted)]">Owner: {a.responsible}</span>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* Continuity Passport Modal */}
      {passportOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="fixed inset-0 bg-black/45" onClick={() => setPassportOpen(false)} />
          <div className="relative z-10 flex max-h-[85vh] w-full max-w-2xl flex-col rounded-2xl border border-[var(--border)] bg-[var(--surface)] shadow-2xl">
            <div className="flex items-center justify-between border-b border-[var(--border)] p-5">
              <div>
                <h2 className="text-base font-bold text-[var(--ink)]">HealSync Continuity Passport</h2>
                <p className="text-xs text-[var(--muted)]">One Patient. One Connected Care Journey ({passport.length} events).</p>
              </div>
              <button onClick={() => setPassportOpen(false)} aria-label="Close Passport" className="text-[var(--muted)] hover:text-[var(--ink)] cursor-pointer">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="flex flex-wrap gap-1.5 border-b border-[var(--border)] px-5 py-3">
              {["", "booking", "prescription", "pharmacy_order", "lab_report", "adherence", "recovery", "emergency"].map((t) => (
                <button
                  key={t || "all"}
                  onClick={() => setFilter(t)}
                  className={`rounded-full px-3 py-1 text-xs font-medium capitalize cursor-pointer ${
                    filter === t ? "bg-[#123b35] text-white" : "bg-[var(--surface-muted)] text-[var(--muted)] hover:text-[var(--ink)]"
                  }`}
                >
                  {t ? t.replace("_", " ") : "All"}
                </button>
              ))}
            </div>
            <div className="flex-1 overflow-y-auto p-5 space-y-3">
              {filteredPassport.map((e) => (
                <div key={e.id} className="rounded-xl border border-[var(--border)] p-3.5 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-[var(--ink)]">{e.title}</span>
                    <span className="font-mono text-[10px] text-[var(--muted)]">{e.timestamp}</span>
                  </div>
                  <div className="text-[var(--muted)] mt-1">{e.event_type.replace("_", " ")} • Status: <span className="font-semibold text-[var(--ink)]">{e.status}</span> • Owner: {e.responsible}</div>
                  <div className="text-[#4c8a7b] font-medium mt-1">Next: {e.next_action}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
