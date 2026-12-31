"use client";

import React, { useState } from "react";
import {
  Activity,
  ArrowRight,
  Bell,
  FileCheck2,
  Microscope,
  Pill,
  ShieldAlert,
  ShieldCheck,
  Stethoscope,
} from "lucide-react";

interface WorkflowStage {
  step: string;
  shortTitle: string;
  title: string;
  owner: string;
  agent: string;
  accentHex: string;
  bgTint: string;
  summary: string;
  flow: string[];
  safety: string;
  icon: React.ReactNode;
}

const STAGES: WorkflowStage[] = [
  {
    step: "01",
    shortTitle: "Onboarding",
    title: "Admin-Verified Onboarding",
    owner: "Admin",
    agent: "Verification Registry",
    accentHex: "#e05a47",
    bgTint: "from-[#e05a47]/14 to-[#faf8f5]",
    summary:
      "Every doctor and pharmacy undergoes physical credential verification and an in-person interview before Admin activates the account. Unverified accounts never access patient data.",
    flow: ["Credentials Checked", "In-Person Interview", "Admin Approval", "Account Activated"],
    safety: "Mandatory physical verification before activation.",
    icon: <ShieldCheck className="h-5 w-5" />,
  },
  {
    step: "02",
    shortTitle: "Matching",
    title: "Smart Doctor Matching",
    owner: "Patient • Doctor",
    agent: "Doctor Agent",
    accentHex: "#2e8b67",
    bgTint: "from-[#2e8b67]/14 to-[#faf8f5]",
    summary:
      "Ranks available doctors using specialization, city, language preference, clinical urgency, and live slot workload, then proposes appointment options for confirmation.",
    flow: ["Profile & Needs", "Slot Ranking", "Proposal Created", "Booking Confirmed"],
    safety: "Recommends only; never auto-confirms critical care.",
    icon: <Stethoscope className="h-5 w-5" />,
  },
  {
    step: "03",
    shortTitle: "Rx Consent",
    title: "Prescription & Patient Consent",
    owner: "Doctor • Patient",
    agent: "Master Orchestrator",
    accentHex: "#c69214",
    bgTint: "from-[#e6b43c]/18 to-[#faf8f5]",
    summary:
      "After the doctor digitally confirms a prescription, the patient receives a secure email to APPROVE or DENY HealSync pharmacy fulfilment. Denied prescriptions stay strictly private.",
    flow: ["Doctor Confirms Rx", "Consent Email Sent", "APPROVE / DENY", "Decision Audited"],
    safety: "Never shared with pharmacies before patient approval.",
    icon: <FileCheck2 className="h-5 w-5" />,
  },
  {
    step: "04",
    shortTitle: "Pharmacy",
    title: "Pharmacy & Delivery Tracking",
    owner: "Pharmacist",
    agent: "Pharmacy Agent",
    accentHex: "#1b3b6f",
    bgTint: "from-[#1b3b6f]/14 to-[#faf8f5]",
    summary:
      "Converts approved prescriptions into pharmacy orders with transactional stock validation, low-stock alerts, and step-by-step delivery status updates to the patient.",
    flow: ["Rx Received", "Stock Check", "Packed & Dispatched", "Delivered"],
    safety: "Pharmacist cannot modify or author prescriptions.",
    icon: <Pill className="h-5 w-5" />,
  },
  {
    step: "05",
    shortTitle: "Labs",
    title: "Home Diagnostics & Reports",
    owner: "Lab Technician",
    agent: "Diagnostic & Report Agents",
    accentHex: "#c69214",
    bgTint: "from-[#e6b43c]/18 to-[#faf8f5]",
    summary:
      "Assigns nearby technicians for home sample collection, supports secure PDF/image report uploads, and gates access to the patient and treating doctor with verification status.",
    flow: ["Test Ordered", "Sample Collected", "Report Uploaded", "Doctor Verified"],
    safety: "Private storage; unrelated patients blocked.",
    icon: <Microscope className="h-5 w-5" />,
  },
  {
    step: "06",
    shortTitle: "Reminders",
    title: "Smart Reminders & Voice",
    owner: "Patient • Doctor",
    agent: "Adherence Agent",
    accentHex: "#1b3b6f",
    bgTint: "from-[#1b3b6f]/14 to-[#faf8f5]",
    summary:
      "Schedules morning, afternoon, evening, refill, and consultation reminders with Taken, Not Taken, Remind Me Later, and Need Help responses plus Hindi/English voice nudges.",
    flow: ["Scheduled Reminder", "4-Option Response", "Voice Follow-Up", "Doctor Alert"],
    safety: "All responses logged with timestamp and dedupe.",
    icon: <Bell className="h-5 w-5" />,
  },
  {
    step: "07",
    shortTitle: "Recovery",
    title: "Recovery Loop & Care Gaps",
    owner: "Patient • Care Team",
    agent: "Follow-Up Agent",
    accentHex: "#2e8b67",
    bgTint: "from-[#2e8b67]/14 to-[#faf8f5]",
    summary:
      "Monitors post-treatment check-ins (Better / Same / Worse), feeds HealSync Pulse priority alerts, detects stalled care gaps, and unifies history in the Continuity Passport.",
    flow: ["Check-in Logged", "Care Gap Scan", "Pulse Alert", "Continuity Passport"],
    safety: "Patient's original input is never replaced by AI summaries.",
    icon: <Activity className="h-5 w-5" />,
  },
  {
    step: "08",
    shortTitle: "Governance",
    title: "Email Policy & Self-Healing",
    owner: "Admin • Service Bot",
    agent: "Healing Engine & Policy Gate",
    accentHex: "#e05a47",
    bgTint: "from-[#e05a47]/14 to-[#faf8f5]",
    summary:
      "Centralized sender→recipient allowlists prevent arbitrary emails, smart-route patient replies to the right agent, retry failed tasks with backoff, and log every event append-only.",
    flow: ["Policy Check", "Smart Auto-Reply", "Retry Failed Task", "Audit Trail"],
    safety: "No arbitrary recipients; self-email blocked by default.",
    icon: <ShieldCheck className="h-5 w-5" />,
  },
];

export default function WorkflowShowcase() {
  const [active, setActive] = useState(0);

  return (
    <div className="space-y-5">
      {/* Desktop: horizontal open-up hover accordion */}
      <div
        className="hidden lg:flex gap-2.5 h-[360px] w-full"
        role="tablist"
        aria-label="HealSync AI End-to-End Workflow Stages"
      >
        {STAGES.map((stage, idx) => {
          const isOpen = active === idx;
          return (
            <button
              key={stage.step}
              type="button"
              role="tab"
              aria-selected={isOpen}
              onMouseEnter={() => setActive(idx)}
              onFocus={() => setActive(idx)}
              onClick={() => setActive(idx)}
              style={{
                borderColor: isOpen ? stage.accentHex : "var(--border)",
                flex: isOpen ? "4.6 1 0%" : "0.72 1 0%",
              }}
              className={`group relative overflow-hidden rounded-2xl border bg-[var(--surface)] text-left transition-[flex,border-color,box-shadow] duration-500 ease-[cubic-bezier(0.22,1,0.36,1)] cursor-pointer ${
                isOpen ? "shadow-xl" : "hover:shadow-md"
              }`}
            >
              {/* Top accent bar */}
              <div
                className="absolute inset-x-0 top-0 h-1.5 transition-opacity duration-300"
                style={{ background: stage.accentHex, opacity: isOpen ? 1 : 0.45 }}
              />

              {/* Collapsed spine view */}
              <div
                className={`absolute inset-0 flex flex-col items-center justify-between py-6 px-2 transition-opacity duration-200 ${
                  isOpen ? "opacity-0 pointer-events-none" : "opacity-100"
                }`}
              >
                <span
                  className="font-mono text-xs font-bold"
                  style={{ color: stage.accentHex }}
                >
                  {stage.step}
                </span>
                <span className="[writing-mode:vertical-rl] rotate-180 text-xs font-bold uppercase tracking-[0.14em] text-[var(--ink)]">
                  {stage.shortTitle}
                </span>
                <span style={{ color: stage.accentHex }}>{stage.icon}</span>
              </div>

              {/* Expanded showcase view */}
              <div
                className={`flex h-full flex-col justify-between p-7 transition-all duration-400 ${
                  isOpen
                    ? "opacity-100 translate-y-0 delay-100"
                    : "opacity-0 translate-y-2 pointer-events-none"
                }`}
              >
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex items-center gap-2.5">
                      <span
                        className="flex h-9 w-9 items-center justify-center rounded-xl text-white shadow-sm"
                        style={{ background: stage.accentHex }}
                      >
                        {stage.icon}
                      </span>
                      <span
                        className="font-mono text-xs font-bold rounded-md px-2 py-0.5 bg-[var(--surface-muted)] border"
                        style={{ color: stage.accentHex, borderColor: `${stage.accentHex}55` }}
                      >
                        STAGE {stage.step} / 08
                      </span>
                    </div>
                    <span className="rounded-full bg-[var(--surface-muted)] border border-[var(--border)] px-3 py-1 text-[11px] font-semibold text-[var(--ink)]">
                      {stage.owner}
                    </span>
                  </div>

                  <h3 className="mt-5 text-2xl font-bold tracking-tight text-[var(--ink)]">
                    {stage.title}
                  </h3>
                  <p className="mt-1.5 text-xs font-medium text-[var(--muted)]">
                    Powered by:{" "}
                    <span className="hs-font-label inline-block rounded-md border border-[var(--border)] bg-[var(--surface-muted)] px-2 py-0.5 text-[10px] text-[var(--ink)] ml-1">
                      {stage.agent}
                    </span>
                  </p>
                  <p className="mt-3 hs-font-desc text-lg leading-relaxed text-[var(--ink)] opacity-90 max-w-2xl">
                    {stage.summary}
                  </p>
                </div>

                <div className="space-y-4">
                  {/* Mini end-to-end flow chips */}
                  <div className="flex flex-wrap items-center gap-2">
                    {stage.flow.map((f, fi) => (
                      <React.Fragment key={f}>
                        <span className="rounded-lg border border-[var(--border)] bg-[var(--surface-muted)] px-3 py-1.5 text-xs font-semibold text-[var(--ink)] shadow-2xs">
                          {f}
                        </span>
                        {fi < stage.flow.length - 1 && (
                          <ArrowRight className="h-3.5 w-3.5 text-[var(--muted)] shrink-0" />
                        )}
                      </React.Fragment>
                    ))}
                  </div>

                  <div className="flex items-center justify-between border-t border-[var(--border)] pt-3 text-xs">
                    <span className="font-medium text-[var(--ink)] opacity-85">
                      <strong className="hs-font-label text-[10px] mr-1">Safety Gate:</strong> {stage.safety}
                    </span>
                    <span className="font-mono text-[11px] font-semibold text-[var(--muted)]">
                      Hover any stage →
                    </span>
                  </div>
                </div>
              </div>
            </button>
          );
        })}
      </div>

      {/* Mobile / Tablet: stacked hover/tap expandable cards */}
      <div className="grid gap-3 lg:hidden">
        {STAGES.map((stage, idx) => {
          const isOpen = active === idx;
          return (
            <button
              key={stage.step}
              type="button"
              onClick={() => setActive(idx)}
              style={{ borderColor: isOpen ? stage.accentHex : "var(--border)" }}
              className="rounded-2xl border bg-[var(--surface)] p-4 text-left transition-all shadow-2xs"
            >
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span
                    className="flex h-8 w-8 items-center justify-center rounded-lg text-white"
                    style={{ background: stage.accentHex }}
                  >
                    {stage.icon}
                  </span>
                  <div>
                    <div className="text-[11px] font-mono font-bold" style={{ color: stage.accentHex }}>
                      STAGE {stage.step}
                    </div>
                    <div className="text-sm font-bold text-[var(--ink)]">{stage.title}</div>
                  </div>
                </div>
                <span className="text-[11px] font-semibold text-[var(--muted)]">{stage.owner}</span>
              </div>
              {isOpen && (
                <div className="mt-3 pt-3 border-t border-[var(--border)] space-y-2.5">
                  <p className="text-xs leading-relaxed text-[var(--muted)]">{stage.summary}</p>
                  <div className="flex flex-wrap items-center gap-1.5">
                    {stage.flow.map((f, fi) => (
                      <React.Fragment key={f}>
                        <span className="rounded-md border border-[var(--border)] bg-[var(--surface-muted)] px-2 py-1 text-[11px] font-semibold text-[var(--ink)]">
                          {f}
                        </span>
                        {fi < stage.flow.length - 1 && (
                          <ArrowRight className="h-3 w-3 text-[var(--muted)]" />
                        )}
                      </React.Fragment>
                    ))}
                  </div>
                  <div className="text-[11px] text-[var(--muted)]">
                    <strong className="text-[var(--ink)]">Safety:</strong> {stage.safety}
                  </div>
                </div>
              )}
            </button>
          );
        })}
      </div>

      {/* Connected End-to-End Progress Bar */}
      <div className="flex items-center gap-1.5 px-1" aria-hidden="true">
        {STAGES.map((stage, idx) => (
          <button
            key={stage.step}
            type="button"
            onClick={() => setActive(idx)}
            style={{
              background: idx <= active ? stage.accentHex : "#e5dfd5",
            }}
            className={`h-1.5 rounded-full transition-all duration-300 cursor-pointer ${
              idx === active ? "flex-[2.2]" : "flex-1 opacity-60 hover:opacity-100"
            }`}
          />
        ))}
      </div>
    </div>
  );
}
