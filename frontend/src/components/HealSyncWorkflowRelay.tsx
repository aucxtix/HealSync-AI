"use client";

import React, { useState } from "react";
import {
  ArrowRight,
  Bell,
  FileCheck2,
  Mail,
  Microscope,
  Pill,
  RefreshCw,
  ShieldCheck,
  Stethoscope,
} from "lucide-react";
import AgentRelay, { RelayAgent } from "@/components/AgentRelay";

interface AgentDetail extends RelayAgent {
  stage: string;
  senderIdentity: string;
  portal: string;
  summary: string;
  flow: string[];
  safety: string;
}

const HEALSYNC_AGENTS: AgentDetail[] = [
  {
    id: "doctor",
    name: "Doctor Agent",
    task: "Matching & consult slots",
    color: "#2e8b67",
    icon: <Stethoscope className="h-[18px] w-[18px]" />,
    stage: "STAGE 01–02",
    senderIdentity: "Doctor | HealSync AI",
    portal: "Patient & Doctor Portals",
    summary:
      "Matches patients with Admin-verified doctors by specialty, city, language, and live slot availability, then proposes appointments for confirmation.",
    flow: ["Verified Pool", "Smart Rank", "Slot Proposal", "Booking Email"],
    safety: "Proposal-only; never confirms critical bookings autonomously.",
  },
  {
    id: "consent",
    name: "Rx Consent Gate",
    task: "Patient APPROVE / DENY",
    color: "#c69214",
    icon: <FileCheck2 className="h-[18px] w-[18px]" />,
    stage: "STAGE 03",
    senderIdentity: "HealSync AI System",
    portal: "Patient Portal",
    summary:
      "Sends a secure consent email immediately after a doctor confirms a prescription. Only when the patient chooses APPROVE is the Rx routed to verified pharmacies.",
    flow: ["Rx Confirmed", "Consent Email", "APPROVE / DENY", "Audit Record"],
    safety: "Prescriptions are never shared with pharmacies before patient approval.",
  },
  {
    id: "pharmacy",
    name: "Pharmacy Agent",
    task: "Stock & order fulfilment",
    color: "#1b3b6f",
    icon: <Pill className="h-[18px] w-[18px]" />,
    stage: "STAGE 04",
    senderIdentity: "Pharmacy | HealSync AI",
    portal: "Pharmacist Portal",
    summary:
      "Checks live stock across Admin-verified pharmacies, creates fulfilment orders for approved prescriptions, and tracks status from packing to delivery.",
    flow: ["Rx Received", "Stock Check", "Order Confirmed", "Delivered"],
    safety: "Pharmacists cannot author or modify approved prescriptions.",
  },
  {
    id: "lab",
    name: "Diagnostic Agent",
    task: "Home visits & lab PDFs",
    color: "#d9822b",
    icon: <Microscope className="h-[18px] w-[18px]" />,
    stage: "STAGE 05",
    senderIdentity: "System Agent (Lab Relay)",
    portal: "Lab Technician Portal",
    summary:
      "Coordinates service-area technicians for home sample collection, updates visit status live, and stores PDF/image lab reports for authorized review.",
    flow: ["Test Ordered", "Sample Taken", "PDF Uploaded", "Doctor Verified"],
    safety: "Private file access scoped strictly to patient and treating doctor.",
  },
  {
    id: "adherence",
    name: "Adherence Agent",
    task: "Smart reminders & voice",
    color: "#e05a47",
    icon: <Bell className="h-[18px] w-[18px]" />,
    stage: "STAGE 06",
    senderIdentity: "HealSync AI System",
    portal: "Patient & Doctor Portals",
    summary:
      "Delivers morning, afternoon, and evening reminders with Taken / Not Taken / Remind Me Later / Need Help responses and patient-only audio nudges.",
    flow: ["Dose Due", "4-Option Reply", "Patient Audio", "Doctor Notice"],
    safety: "Voice .wav reminders go only to the patient; doctors receive text-only alerts.",
  },
  {
    id: "healing",
    name: "Healing & Audit",
    task: "Email policy & retries",
    color: "#2e8b67",
    icon: <RefreshCw className="h-[18px] w-[18px]" />,
    stage: "STAGE 07–08",
    senderIdentity: "HealSync AI Admin",
    portal: "Admin Command Centre",
    summary:
      "Enforces the sender→recipient email permission matrix, smart-routes inbound replies, retries failed tasks with backoff, and writes append-only audit logs.",
    flow: ["Policy Check", "Smart Routing", "Task Healing", "Audit Trail"],
    safety: "Blocks arbitrary recipients and enforces double-submit protection.",
  },
];

export default function HealSyncWorkflowRelay() {
  const [selectedId, setSelectedId] = useState<string>("doctor");
  const current = HEALSYNC_AGENTS.find((a) => a.id === selectedId) ?? HEALSYNC_AGENTS[0];

  return (
    <div className="mt-10 rounded-3xl border border-[var(--border)] bg-[var(--surface-muted)]/55 p-6 sm:p-8 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-7">
        <div>
          <span className="hs-font-label inline-flex items-center gap-1.5 rounded-full border border-[#1b3b6f]/25 bg-[#1b3b6f]/10 px-3 py-1 text-[10px] text-[#1b3b6f] dark:text-[#93c5fd]">
            Live Multi-Agent Dispatch
          </span>
          <h3 className="mt-2.5 text-2xl sm:text-3xl font-semibold tracking-tight text-[var(--ink)]">
            Master Router to specialized agents
          </h3>
          <p className="hs-font-desc mt-1 text-lg text-[var(--ink)] opacity-80">
            Select any agent to trace the routing signal, safety gate, and email identity.
          </p>
        </div>
        <div className="inline-flex items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-3.5 py-1.5 text-xs font-semibold text-[var(--ink)]">
          <span className="h-2 w-2 rounded-full" style={{ background: current.color }} />
          Routing to {current.name}
        </div>
      </div>

      <div className="grid gap-8 lg:grid-cols-12 lg:items-center">
        {/* Left: React Bits AgentRelay Diagram */}
        <div className="lg:col-span-6 flex justify-center overflow-x-auto pb-5 lg:pb-0">
          <AgentRelay
            agents={HEALSYNC_AGENTS}
            value={selectedId}
            onChange={setSelectedId}
            label="Master"
            width={460}
            spacing={10}
            duration={760}
            showTasks
            colored
          />
        </div>

        {/* Right: Synchronized Agent Detail Card */}
        <div
          key={current.id}
          className="lg:col-span-6 rounded-2xl border bg-[var(--surface)] p-6 sm:p-7 shadow-sm transition-colors"
          style={{ borderColor: `${current.color}55` }}
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <span
                className="flex h-11 w-11 items-center justify-center rounded-xl text-white shadow-sm"
                style={{ background: current.color }}
              >
                {current.icon}
              </span>
              <div>
                <div className="font-mono text-[11px] font-bold" style={{ color: current.color }}>
                  {current.stage}
                </div>
                <h4 className="hs-font-heading text-2xl font-bold text-[var(--ink)] leading-tight">
                  {current.name}
                </h4>
              </div>
            </div>
            <span className="rounded-full border border-[var(--border)] bg-[var(--surface-muted)] px-3 py-1 text-[11px] font-semibold text-[var(--ink)]">
              {current.portal}
            </span>
          </div>

          <p className="mt-4 hs-font-desc text-lg leading-relaxed text-[var(--ink)] opacity-90">
            {current.summary}
          </p>

          {/* 4-Step Flow Chips */}
          <div className="mt-5 flex flex-wrap items-center gap-2">
            {current.flow.map((step, i) => (
              <React.Fragment key={step}>
                <span
                  className="rounded-lg border px-2.5 py-1 text-xs font-semibold text-[var(--ink)] bg-[var(--surface-muted)]"
                  style={{ borderColor: i === current.flow.length - 1 ? `${current.color}70` : "var(--border)" }}
                >
                  {step}
                </span>
                {i < current.flow.length - 1 && (
                  <ArrowRight className="h-3.5 w-3.5 text-[var(--muted)] shrink-0" />
                )}
              </React.Fragment>
            ))}
          </div>

          {/* Sender + Safety Footer */}
          <div className="mt-6 grid gap-3 sm:grid-cols-2 border-t border-[var(--border)] pt-4 text-xs">
            <div className="flex items-start gap-2">
              <Mail className="h-4 w-4 shrink-0 mt-0.5" style={{ color: current.color }} />
              <div>
                <div className="hs-font-label text-[9px] text-[var(--muted)]">Authorized Sender</div>
                <div className="font-semibold text-[var(--ink)] mt-0.5">{current.senderIdentity}</div>
              </div>
            </div>
            <div className="flex items-start gap-2">
              <ShieldCheck className="h-4 w-4 shrink-0 mt-0.5 text-[#2e8b67]" />
              <div>
                <div className="hs-font-label text-[9px] text-[var(--muted)]">Deterministic Gate</div>
                <div className="text-[var(--ink)] opacity-90 mt-0.5">{current.safety}</div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
