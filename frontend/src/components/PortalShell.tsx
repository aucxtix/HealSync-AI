"use client";

import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  LogOut,
  Menu,
  Play,
  X,
} from "lucide-react";
import { HealSyncLogo } from "@/components/HealSyncLogo";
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
  let cls = "bg-[var(--surface-muted)] text-[var(--ink)] border-[var(--border)]";
  if (["confirmed", "active", "delivered", "done", "verified", "completed", "improving", "ok", "configured", "live"].includes(s)) {
    cls = "bg-[#38866b]/15 text-[#1d5147] dark:text-[#6fd1ad] border-[#38866b]/35";
  } else if (["awaiting_approval", "proposed", "processing", "out for delivery", "scheduled", "assigned", "pending", "fallback", "sandbox", "neural_fallback", "demo", "low stock"].includes(s)) {
    cls = "bg-[#d69b42]/15 text-[#92560c] dark:text-[#fcd34d] border-[#d69b42]/35";
  } else if (["rejected", "declined", "failed", "escalated", "suspended", "severe", "worse", "high", "emergency", "cancelled", "out of stock"].includes(s)) {
    cls = "bg-[#c74747]/15 text-[#a62c2c] dark:text-[#fca5a5] border-[#c74747]/35";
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
      ? "text-[#c74747] dark:text-[#fca5a5]"
      : tone === "teal"
      ? "text-[#1d5147] dark:text-[#6fd1ad]"
      : "text-[var(--ink)]";
  const ringBg =
    tone === "danger"
      ? "bg-[#c74747]/15 text-[#c74747] dark:text-[#fca5a5]"
      : tone === "teal"
      ? "bg-[#4c8a7b]/15 text-[#1d5147] dark:text-[#7ec2b1]"
      : "bg-[var(--surface-muted)] text-[var(--ink)]";

  return (
    <div className="hs-card p-5 flex flex-col justify-between gap-3 transition-shadow hover:shadow-md">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-[var(--muted)]">{label}</span>
        {icon && <span className={`flex h-8 w-8 items-center justify-center rounded-lg border border-[var(--border)] ${ringBg}`}>{icon}</span>}
      </div>
      <div className={`text-2xl font-bold tracking-tight ${valueColor}`}>{value}</div>
      {hint && <p className="text-xs text-[var(--muted)]">{hint}</p>}
    </div>
  );
}

export function Toast({ message, type = "ok", onClose }: { message: string; type?: "ok" | "error"; onClose: () => void }) {
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (!message) return;
    const ms = type === "error" ? 7000 : 4500;
    const id = window.setTimeout(onClose, ms);
    return () => window.clearTimeout(id);
  }, [message, type, onClose]);

  if (!message || !mounted) return null;
  return createPortal(
    <div
      role={type === "error" ? "alert" : "status"}
      aria-live={type === "error" ? "assertive" : "polite"}
      className={`hs-toast-in fixed bottom-5 right-5 z-[1100] flex max-w-md items-center gap-3 rounded-xl border px-4 py-3 text-sm font-medium shadow-xl ${
        type === "error"
          ? "bg-[#fef2f2] dark:bg-[#2c1518] border-[#c73e3a]/40 text-[#991b1b] dark:text-[#fca5a5]"
          : "bg-[#0f172a] dark:bg-[#faf8f5] border-[#2b3548] dark:border-[#e5dfd5] text-[#faf8f5] dark:text-[#0f172a]"
      }`}
    >
      <span className="leading-snug">{message}</span>
      <button onClick={onClose} aria-label="Dismiss notification" className="shrink-0 opacity-75 hover:opacity-100 cursor-pointer">
        <X className="w-4 h-4" />
      </button>
    </div>,
    document.body
  );
}

function GlidingSidebarNav({
  portalName,
  navItems,
  activeTab,
  onSelect,
}: {
  portalName: string;
  navItems: NavItem[];
  activeTab: string;
  onSelect: (id: string) => void;
}) {
  const itemRefs = useRef<Record<string, HTMLButtonElement | null>>({});
  const [activePill, setActivePill] = useState<{ top: number; height: number; ready: boolean }>({
    top: 0,
    height: 40,
    ready: false,
  });
  const [hoverPill, setHoverPill] = useState<{ top: number; height: number; visible: boolean }>({
    top: 0,
    height: 40,
    visible: false,
  });

  const measureActive = useCallback(() => {
    const el = itemRefs.current[activeTab];
    if (!el) return;
    setActivePill({ top: el.offsetTop, height: el.offsetHeight, ready: true });
  }, [activeTab]);

  useLayoutEffect(() => {
    measureActive();
  }, [measureActive, navItems.length]);

  useEffect(() => {
    window.addEventListener("resize", measureActive);
    return () => window.removeEventListener("resize", measureActive);
  }, [measureActive]);

  const handleEnter = (id: string) => {
    const el = itemRefs.current[id];
    if (!el) return;
    setHoverPill({ top: el.offsetTop, height: el.offsetHeight, visible: true });
  };

  return (
    <nav
      className="relative flex-1 overflow-y-auto px-3 py-4"
      aria-label={portalName}
      onPointerLeave={() => setHoverPill((prev) => ({ ...prev, visible: false }))}
    >
      <div className="relative">
        {/* Gliding hover highlight pill (GlideSelect-style travelling highlight) */}
        <span
          aria-hidden="true"
          className="pointer-events-none absolute left-0 right-0 top-0 rounded-xl bg-white/10 ring-1 ring-white/10 motion-reduce:transition-none"
          style={{
            transform: `translateY(${hoverPill.top}px)`,
            height: `${hoverPill.height}px`,
            opacity: hoverPill.visible ? 1 : 0,
            transition:
              "transform 220ms cubic-bezier(0.23, 1, 0.32, 1), height 220ms cubic-bezier(0.23, 1, 0.32, 1), opacity 160ms ease",
          }}
        />
        {/* Gliding active selection pill */}
        <span
          aria-hidden="true"
          className="pointer-events-none absolute left-0 right-0 top-0 rounded-xl bg-[#e05a47] shadow-md shadow-[#e05a47]/25 motion-reduce:transition-none"
          style={{
            transform: `translateY(${activePill.top}px)`,
            height: `${activePill.height}px`,
            opacity: activePill.ready ? 1 : 0,
            transition:
              "transform 280ms cubic-bezier(0.23, 1, 0.32, 1), height 260ms cubic-bezier(0.23, 1, 0.32, 1), opacity 180ms ease",
          }}
        />
        <div className="space-y-1">
          {navItems.map((item) => {
            const active = item.id === activeTab;
            return (
              <button
                key={item.id}
                ref={(el) => {
                  itemRefs.current[item.id] = el;
                }}
                type="button"
                onPointerEnter={() => handleEnter(item.id)}
                onFocus={() => handleEnter(item.id)}
                onClick={() => onSelect(item.id)}
                aria-current={active ? "page" : undefined}
                className={`relative z-10 flex w-full items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-medium transition-[color,transform] duration-150 active:scale-[0.985] cursor-pointer ${
                  active ? "text-white" : "text-slate-300 hover:text-white"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  <span className="transition-transform duration-200">{item.icon}</span>
                  <span>{item.label}</span>
                </span>
                {item.badge !== undefined && item.badge > 0 && (
                  <span
                    className={`rounded-full px-2 py-0.5 text-[11px] font-bold transition-colors ${
                      active ? "bg-white/25 text-white" : "bg-[#e05a47]/20 text-[#f28574]"
                    }`}
                  >
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>
    </nav>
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
  const [mounted, setMounted] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [demoOpen, setDemoOpen] = useState(false);

  useEffect(() => {
    setMounted(true);
  }, []);

  useEffect(() => {
    if (!demoOpen && !drawerOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setDemoOpen(false);
        setDrawerOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [demoOpen, drawerOpen]);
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
    <div className="flex h-full flex-col bg-[#0f172a] text-[#f7f4ef] border-r border-[#1e293b]">
      <div className="flex items-center justify-between px-5 py-5 border-b border-[#1e293b]">
        <Link href="/" className="flex items-center gap-2.5">
          <HealSyncLogo size={38} className="shadow-md rounded-[11px]" />
          <div>
            <div className="hs-font-heading text-base font-bold tracking-tight text-white leading-none">HealSync AI</div>
            <div className="text-[11px] font-medium text-[#f28574] mt-1">{roleLabel}</div>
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

      <GlidingSidebarNav
        portalName={portalName}
        navItems={navItems}
        activeTab={activeTab}
        onSelect={(id) => {
          onTabChange(id);
          setDrawerOpen(false);
        }}
      />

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
      {/* Desktop Collapsible Sidebar with Smooth Slide + Width Transition */}
      <aside
        aria-hidden={!sidebarOpen}
        className={`hidden lg:block shrink-0 sticky top-0 h-screen overflow-hidden transition-[width,opacity] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
          sidebarOpen ? "w-64 opacity-100" : "w-0 opacity-0 pointer-events-none"
        }`}
      >
        <div
          className={`w-64 h-full transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
            sidebarOpen ? "translate-x-0" : "-translate-x-full"
          }`}
        >
          {sidebarContent}
        </div>
      </aside>

      {/* Mobile Slide-Over Drawer with Opening & Closing Animation */}
      <div
        aria-hidden={!drawerOpen}
        className={`fixed inset-0 z-50 flex lg:hidden transition-[visibility] duration-300 ${
          drawerOpen ? "visible pointer-events-auto" : "invisible pointer-events-none"
        }`}
      >
        <div
          className={`fixed inset-0 bg-slate-950/50 backdrop-blur-xs transition-opacity duration-300 ease-out ${
            drawerOpen ? "opacity-100" : "opacity-0"
          }`}
          onClick={() => setDrawerOpen(false)}
        />
        <div
          className={`relative z-10 w-64 max-w-[82vw] h-full shadow-2xl transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
            drawerOpen ? "translate-x-0" : "-translate-x-full"
          }`}
        >
          {sidebarContent}
        </div>
      </div>

      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-30 flex items-center justify-between border-b border-[var(--border)] bg-[var(--surface)]/95 backdrop-blur px-4 sm:px-8 h-16">
          <div className="flex items-center gap-3 min-w-0">
            {/* Mobile & Desktop Menu + / Close × toggle */}
            <button
              onClick={() => setDrawerOpen((prev) => !prev)}
              aria-expanded={drawerOpen}
              className="lg:hidden inline-flex items-center gap-2 rounded-full border-2 border-[#e05a47] bg-[#0f172a] dark:bg-[#faf8f5] px-4 py-2 text-sm font-bold text-[#faf8f5] dark:text-[#0f172a] shadow-sm active:scale-95 transition-all duration-200 cursor-pointer"
              aria-label={drawerOpen ? "Close navigation menu" : "Open navigation menu"}
            >
              <span>{drawerOpen ? "Close" : "Menu"}</span>
              <span className={`inline-flex transition-transform duration-300 ${drawerOpen ? "rotate-90" : "rotate-0"}`}>
                {drawerOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
              </span>
            </button>
            <button
              onClick={() => setSidebarOpen((prev) => !prev)}
              aria-expanded={sidebarOpen}
              className="hidden lg:inline-flex items-center gap-2 rounded-full border-2 border-[#e05a47] bg-[#0f172a] dark:bg-[#faf8f5] px-4 py-1.5 text-xs font-bold text-[#faf8f5] dark:text-[#0f172a] shadow-sm hover:opacity-90 active:scale-95 transition-all duration-200 cursor-pointer"
              aria-label={sidebarOpen ? "Close sidebar menu" : "Open sidebar menu"}
              title={sidebarOpen ? "Close sidebar menu" : "Open sidebar menu"}
            >
              <span>{sidebarOpen ? "Close" : "Menu"}</span>
              <span className={`inline-flex transition-transform duration-300 ${sidebarOpen ? "rotate-90" : "rotate-0"}`}>
                {sidebarOpen ? <X className="h-3.5 w-3.5" /> : <Menu className="h-3.5 w-3.5" />}
              </span>
            </button>
            <h1 className="truncate text-base sm:text-lg font-bold tracking-tight text-[var(--ink)]">
              {portalName}
            </h1>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <PulseControls user={user} />
            <ThemeToggle compact />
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
            <div className="hs-card mb-6 p-5 border-[#4c8a7b]/40 bg-[#4c8a7b]/10">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-sm font-bold text-[var(--ink)]">Demo Result — {demoResults.title}</h2>
                <button onClick={() => setDemoResults(null)} aria-label="Close demo results" className="text-[var(--muted)] hover:text-[var(--ink)] cursor-pointer">
                  <X className="h-4 w-4" />
                </button>
              </div>
              <div className="grid gap-2.5 sm:grid-cols-2">
                {demoResults.steps.map((s, idx) => (
                  <div key={idx} className="flex items-start justify-between gap-3 rounded-xl bg-[var(--surface)] border border-[var(--border)] p-3.5 text-xs">
                    <div>
                      <div className="font-semibold text-[var(--ink)]">{s.step}</div>
                      <div className="text-[var(--muted)] mt-0.5">{s.detail}</div>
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

      {mounted && demoOpen && createPortal(
        <div className="fixed inset-0 z-[999] flex items-center justify-center p-4">
          <div className="hs-backdrop-in fixed inset-0 bg-[var(--overlay-color)] backdrop-blur-[2px]" onClick={() => !demoBusy && setDemoOpen(false)} />
          <div role="dialog" aria-modal="true" aria-label="Choose a Demo Scenario" className="hs-modal-in relative z-10 w-full max-w-lg rounded-2xl border border-[var(--border)] bg-[var(--surface)] text-[var(--ink)] p-6 shadow-2xl">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h2 className="text-base font-bold text-[var(--ink)]">Choose a Demo Workflow</h2>
                <p className="text-xs text-[var(--muted)] mt-0.5">Select an operation to execute live for your {roleLabel}.</p>
              </div>
              <button onClick={() => setDemoOpen(false)} aria-label="Close modal" className="text-[var(--muted)] hover:text-[var(--ink)] cursor-pointer">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="space-y-2.5 max-h-[60vh] overflow-y-auto">
              {scenarios.map((sc) => (
                <button
                  key={sc.id}
                  disabled={Boolean(demoBusy)}
                  onClick={() => handleRunScenario(sc.id, sc.title)}
                  className="flex w-full items-center justify-between gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/60 p-4 text-left hover:border-[#4c8a7b] hover:bg-[#4c8a7b]/10 transition-colors cursor-pointer disabled:opacity-60"
                >
                  <div>
                    <div className="text-sm font-semibold text-[var(--ink)]">{sc.title}</div>
                    <div className="text-xs text-[var(--muted)] mt-0.5">{sc.desc}</div>
                  </div>
                  <span className="shrink-0 rounded-lg bg-[#1d5147] px-3 py-1.5 text-xs font-semibold text-white">
                    {demoBusy === sc.id ? "Running..." : "Run"}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>,
        document.body
      )}
    </div>
  );
}
