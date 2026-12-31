"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Activity,
  LogOut,
  Menu,
  Play,
  X,
} from "lucide-react";
import { AuthUser, apiFetch, clearSession } from "@/lib/api";
import { PulseControls } from "@/components/PulsePanel";
import { ThemeToggle } from "@/components/ThemeProvider";

export interface NavItem {
  id: string;
  label: string;
  icon: React.ReactNode;
  badge?: number;
}

export function StatusBadge({ status }: { status: string }) {
  const s = (status || "").toLowerCase();
  let cls = "bg-slate-100 text-slate-700 border-slate-200";
  if (["confirmed", "active", "delivered", "done", "verified", "completed", "improving", "ok", "configured", "live"].includes(s)) {
    cls = "bg-teal-50 text-teal-800 border-teal-200";
  } else if (["awaiting_approval", "proposed", "processing", "out for delivery", "scheduled", "assigned", "pending", "fallback", "sandbox", "neural_fallback", "demo", "low stock"].includes(s)) {
    cls = "bg-amber-50 text-amber-800 border-amber-200";
  } else if (["rejected", "declined", "failed", "escalated", "suspended", "severe", "worse", "high", "emergency", "cancelled", "out of stock"].includes(s)) {
    cls = "bg-red-50 text-red-800 border-red-200";
  }
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold capitalize whitespace-nowrap ${cls}`}>
      {status.replace(/_/g, " ")}
    </span>
  );
}

export function MetricTile({
  label,
  value,
  hint,
  icon,
  tone = "default",
}: {
  label: string;
  value: string | number;
  hint?: string;
  icon?: React.ReactNode;
  tone?: "default" | "teal" | "danger";
}) {
  const valueColor =
    tone === "danger"
      ? "text-red-700"
      : tone === "teal"
      ? "text-teal-700"
      : "text-slate-900";
  const ringBg =
    tone === "danger"
      ? "bg-red-50 text-red-600"
      : tone === "teal"
      ? "bg-teal-50 text-teal-700"
      : "bg-slate-100 text-slate-700";

  return (
    <div className="hs-card p-5 flex flex-col justify-between gap-3 transition-shadow hover:shadow-md">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-slate-600">{label}</span>
        {icon && <span className={`flex h-8 w-8 items-center justify-center rounded-lg ${ringBg}`}>{icon}</span>}
      </div>
      <div className={`text-2xl font-bold tracking-tight ${valueColor}`}>{value}</div>
      {hint && <p className="text-xs text-slate-600">{hint}</p>}
    </div>
  );
}

export function Toast({ message, type = "ok", onClose }: { message: string; type?: "ok" | "error"; onClose: () => void }) {
  if (!message) return null;
  return (
    <div
      role="status"
      className={`fixed bottom-5 right-5 z-50 flex items-center gap-3 rounded-xl border px-4 py-3 text-sm font-medium shadow-xl ${
        type === "error"
          ? "bg-red-50 border-red-200 text-red-900"
          : "bg-[#0b1120] border-slate-700 text-white"
      }`}
    >
      <span>{message}</span>
      <button onClick={onClose} aria-label="Dismiss notification" className="opacity-75 hover:opacity-100 cursor-pointer">
        <X className="w-4 h-4" />
      </button>
    </div>
  );
}

export function PortalShell({
  user,
  portalName,
  roleLabel,
  navItems,
  activeTab,
  onTabChange,
  children,
}: {
  user: AuthUser;
  portalName: string;
  roleLabel: string;
  navItems: NavItem[];
  activeTab: string;
  onTabChange: (id: string) => void;
  children: React.ReactNode;
}) {
  const router = useRouter();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [demoOpen, setDemoOpen] = useState(false);
  const [demoBusy, setDemoBusy] = useState<string>("");
  const [scenarios, setScenarios] = useState<Array<{ id: string; title: string; desc: string }>>([]);
  const [demoResults, setDemoResults] = useState<{ title: string; steps: Array<{ step: string; status: string; detail: string }> } | null>(null);

  async function openDemoPicker() {
    setDemoOpen(true);
    try {
      const res = await apiFetch<{ scenarios: Array<{ id: string; title: string; desc: string }> }>("/api/demo/scenarios");
      setScenarios(res.scenarios);
    } catch {
      setScenarios([{ id: "full_summary", title: "Run Full Role Demo", desc: "Execute default workflow verification and email." }]);
    }
  }

  async function handleRunScenario(scenarioId: string, title: string) {
    setDemoBusy(scenarioId);
    try {
      const res = await apiFetch<{ steps: Array<{ step: string; status: string; detail: string }> }>("/api/demo/run", {
        method: "POST",
        body: JSON.stringify({ scenario: scenarioId }),
      });
      setDemoResults({ title, steps: res.steps });
      setDemoOpen(false);
    } catch (err) {
      setDemoResults({
        title,
        steps: [{ step: "Demo Check", status: "failed", detail: err instanceof Error ? err.message : "Failed to run demo." }],
      });
      setDemoOpen(false);
    } finally {
      setDemoBusy("");
    }
  }

  async function handleLogout() {
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
    } catch {
      // clear locally
    }
    clearSession();
    router.push("/login");
  }

  const sidebarContent = (
    <div className="flex h-full flex-col bg-[#0b1120] text-slate-100 border-r border-slate-800">
      <div className="flex items-center justify-between px-5 py-5 border-b border-slate-800">
        <Link href="/" className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-teal-500 to-sky-600 text-white shadow-sm">
            <Activity className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-tight text-white leading-none">HealSync AI</div>
            <div className="text-[11px] font-medium text-teal-300 mt-1">{roleLabel}</div>
          </div>
        </Link>
        <button
          onClick={() => setDrawerOpen(false)}
          className="lg:hidden text-slate-400 hover:text-white"
          aria-label="Close navigation"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1" aria-label={portalName}>
        {navItems.map((item) => {
          const active = item.id === activeTab;
          return (
            <button
              key={item.id}
              onClick={() => {
                onTabChange(item.id);
                setDrawerOpen(false);
              }}
              className={`flex w-full items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors cursor-pointer ${
                active
                  ? "bg-teal-600 text-white shadow-sm"
                  : "text-slate-300 hover:bg-slate-800/80 hover:text-white"
              }`}
            >
              <span className="flex items-center gap-2.5">
                {item.icon}
                <span>{item.label}</span>
              </span>
              {item.badge !== undefined && item.badge > 0 && (
                <span className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${active ? "bg-white/20 text-white" : "bg-teal-500/20 text-teal-300"}`}>
                  {item.badge}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      <div className="border-t border-slate-800 p-4 bg-slate-900/50">
        <div className="mb-3 px-1">
          <div className="truncate text-sm font-semibold text-white">{user.name}</div>
          <div className="truncate text-xs text-slate-400">{user.email}</div>
        </div>
        <button
          onClick={handleLogout}
          className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-700 bg-slate-800/60 px-3 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-700 hover:text-white transition-colors cursor-pointer"
        >
          <LogOut className="h-3.5 w-3.5" />
          Sign out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[var(--bg)] text-[var(--ink)]">
      <aside className="hidden lg:block w-64 shrink-0 sticky top-0 h-screen">
        {sidebarContent}
      </aside>

      {drawerOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-slate-950/50 backdrop-blur-xs" onClick={() => setDrawerOpen(false)} />
          <div className="relative z-10 w-64 max-w-[82vw] h-full">{sidebarContent}</div>
        </div>
      )}

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-30 flex items-center justify-between border-b border-[var(--border)] bg-[var(--surface)]/95 backdrop-blur px-4 sm:px-8 h-16">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setDrawerOpen(true)}
              className="lg:hidden rounded-lg border border-[var(--border)] bg-[var(--surface)] p-2 text-[var(--ink)] hover:bg-[var(--surface-muted)]"
              aria-label="Open navigation"
            >
              <Menu className="h-4 w-4" />
            </button>
            <h1 className="truncate text-base sm:text-lg font-bold tracking-tight text-[var(--ink)]">
              {portalName}
            </h1>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <PulseControls user={user} />
            <ThemeToggle />
            <button
              onClick={openDemoPicker}
              disabled={Boolean(demoBusy)}
              className="hs-btn-teal text-xs py-1.5 px-3"
            >
              <Play className="h-3.5 w-3.5" />
              {demoBusy ? "Running..." : "Run Demo"}
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-8 max-w-7xl w-full mx-auto">
          {demoResults && (
            <div className="hs-card mb-6 p-5 border-teal-200 bg-teal-50/70">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-sm font-bold text-slate-900">Demo Result — {demoResults.title}</h2>
                <button onClick={() => setDemoResults(null)} aria-label="Close demo results" className="text-slate-500 hover:text-slate-900 cursor-pointer">
                  <X className="h-4 w-4" />
                </button>
              </div>
              <div className="grid gap-2.5 sm:grid-cols-2">
                {demoResults.steps.map((s, idx) => (
                  <div key={idx} className="flex items-start justify-between gap-3 rounded-xl bg-white border border-slate-200 p-3.5 text-xs">
                    <div>
                      <div className="font-semibold text-slate-900">{s.step}</div>
                      <div className="text-slate-600 mt-0.5">{s.detail}</div>
                    </div>
                    <StatusBadge status={s.status} />
                  </div>
                ))}
              </div>
            </div>
          )}
          {children}
        </main>
      </div>

      {demoOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="fixed inset-0 bg-slate-950/50 backdrop-blur-xs" onClick={() => !demoBusy && setDemoOpen(false)} />
          <div role="dialog" aria-modal="true" aria-label="Choose a Demo Scenario" className="relative z-10 w-full max-w-lg rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h2 className="text-base font-bold text-slate-900">Choose a Demo Workflow</h2>
                <p className="text-xs text-slate-600 mt-0.5">Select an operation to execute live for your {roleLabel}.</p>
              </div>
              <button onClick={() => setDemoOpen(false)} aria-label="Close modal" className="text-slate-500 hover:text-slate-900 cursor-pointer">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="space-y-2.5 max-h-[60vh] overflow-y-auto">
              {scenarios.map((sc) => (
                <button
                  key={sc.id}
                  disabled={Boolean(demoBusy)}
                  onClick={() => handleRunScenario(sc.id, sc.title)}
                  className="flex w-full items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4 text-left hover:border-teal-500 hover:bg-teal-50/40 transition-colors cursor-pointer disabled:opacity-60"
                >
                  <div>
                    <div className="text-sm font-semibold text-slate-900">{sc.title}</div>
                    <div className="text-xs text-slate-600 mt-0.5">{sc.desc}</div>
                  </div>
                  <span className="shrink-0 rounded-lg bg-teal-600 px-3 py-1.5 text-xs font-semibold text-white">
                    {demoBusy === sc.id ? "Running..." : "Run"}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
