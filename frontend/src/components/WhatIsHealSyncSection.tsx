"use client";

import React, { useState } from "react";
import {
  BellRing,
  Bot,
  Building2,
  CheckCircle2,
  FileText,
  FlaskConical,
  ShieldCheck,
  Stethoscope,
  UserCheck,
} from "lucide-react";
import { FadeContent, SplitText, SpotlightCard } from "@/components/ReactBits";

interface EcosystemNode {
  id: string;
  label: string;
  shortRole: string;
  icon: React.ReactNode;
  accent: string;
  summary: string;
  controls: string[];
}

const ECOSYSTEM_NODES: EcosystemNode[] = [
  {
    id: "patient",
    label: "Patient",
    shortRole: "Consent & Continuity Owner",
    icon: <UserCheck className="w-5 h-5" />,
    accent: "var(--accent-green)",
    summary:
      "Patients book appointments, upload lab reports, review verified prescriptions, explicitly approve or deny pharmacy forwarding, and respond to medication reminders.",
    controls: [
      "Controls pharmacy sharing via one-click Approve or Deny consent",
      "Views verified prescriptions, diagnostic updates & adherence history in one place",
    ],
  },
  {
    id: "doctor",
    label: "Doctor",
    shortRole: "Clinical Authority",
    icon: <Stethoscope className="w-5 h-5" />,
    accent: "var(--accent-navy)",
    summary:
      "Admin-verified doctors review assigned patient history, conduct consultations, order lab tests, and create digitally confirmed prescriptions.",
    controls: [
      "Only qualified doctors can create or modify approved prescriptions",
      "Receives alerts for patient follow-ups and reported medication difficulties",
    ],
  },
  {
    id: "pharmacy",
    label: "Verified Pharmacies",
    shortRole: "Consent-Gated Fulfilment",
    icon: <Building2 className="w-5 h-5" />,
    accent: "var(--accent-coral)",
    summary:
      "Admin-verified pharmacies receive prescription fulfilment requests strictly AFTER patient approval, then update stock and delivery status through transparent stages.",
    controls: [
      "Zero access to prescriptions before explicit patient consent",
      "Physical verification & interview by Admin required before activation",
    ],
  },
  {
    id: "diagnostics",
    label: "Diagnostic Services",
    shortRole: "Sample & Report Coordination",
    icon: <FlaskConical className="w-5 h-5" />,
    accent: "var(--accent-yellow)",
    summary:
      "Lab technicians coordinate diagnostic test appointments, sample collection statuses, and uploaded medical reports accessible to patient and doctor.",
    controls: [
      "Links doctor-ordered tests with scheduled collection & report upload",
      "Notifies patient and treating clinician as soon as reports are ready",
    ],
  },
  {
    id: "reminders",
    label: "Smart Reminders",
    shortRole: "Adherence & Follow-ups",
    icon: <BellRing className="w-5 h-5" />,
    accent: "var(--accent-green)",
    summary:
      "Centralized reminders track prescription doses, consultation schedules, lab appointments, and follow-ups with Taken, Not Taken, Later, or Need Help responses.",
    controls: [
      "Prevents duplicate alerts and logs every adherence response with timestamp",
      "Supports email reminders, in-app nudges & Sarvam AI voice audio when configured",
    ],
  },
  {
    id: "ai",
    label: "AI Coordination",
    shortRole: "Proposal-Only Automation",
    icon: <Bot className="w-5 h-5" />,
    accent: "var(--accent-navy)",
    summary:
      "The Master Agent coordinates specialized sub-agents across inbox routing, task state healing, adherence summaries, and scheduling draft proposals.",
    controls: [
      "Proposal-only pattern backed by deterministic permission & clinical safety rules",
      "Supports coordination only — never replaces qualified healthcare professionals",
    ],
  },
];

const DISCONNECTED_PAINS = [
  "Scattered paper prescriptions, PDFs, and clinic messages across separate apps",
  "Unverified fulfilment handoffs where patients lose visibility after a consultation",
  "Missed medication schedules, forgotten lab appointments, and delayed follow-ups",
];

const CONNECTED_PILLARS = [
  {
    icon: <Stethoscope className="w-4 h-4 text-[var(--accent-navy)]" />,
    title: "Doctor Consultations & Digital Rx",
    desc: "Patients access doctors and manage medical profiles while clinicians review history and confirm prescriptions.",
  },
  {
    icon: <Building2 className="w-4 h-4 text-[var(--accent-coral)]" />,
    title: "Patient Choice Before Pharmacy Sharing",
    desc: "Patients choose whether to Approve HealSync's verified pharmacy network or Deny to buy independently.",
  },
  {
    icon: <FileText className="w-4 h-4 text-[var(--accent-yellow)]" />,
    title: "Diagnostic Tests & Report Access",
    desc: "Lab collections and report uploads stay connected to both the patient passport and treating doctor.",
  },
  {
    icon: <BellRing className="w-4 h-4 text-[var(--accent-green)]" />,
    title: "Medication Adherence & Follow-Up",
    desc: "Smart schedules track doses taken or missed, consultation dates, and refill reminders without duplicate noise.",
  },
];

export default function WhatIsHealSyncSection() {
  const [activeId, setActiveId] = useState<string>("patient");
  const activeNode = ECOSYSTEM_NODES.find((n) => n.id === activeId) || ECOSYSTEM_NODES[0];

  return (
    <section
      id="what-is-healsync"
      className="scroll-mt-24 border-y border-[var(--border)] bg-[var(--surface-muted)]/60 py-20"
    >
      <div className="mx-auto max-w-7xl px-6">
        <FadeContent>
          <div className="grid gap-10 lg:grid-cols-12 lg:items-start">
            {/* Editorial Overview + Core Pillars */}
            <div className="lg:col-span-6">
              <div className="hs-font-label inline-flex items-center gap-2 rounded-full border border-[var(--accent-green)]/35 bg-[var(--accent-green)]/10 px-3.5 py-1.5 text-xs font-bold uppercase tracking-[0.14em] text-[var(--accent-green)]">
                <ShieldCheck className="w-3.5 h-3.5" /> Integrated Continuity of Care
              </div>

              <SplitText
                as="h2"
                text="What is HealSync AI?"
                className="hs-font-heading mt-4 text-4xl sm:text-5xl font-bold tracking-tight text-[var(--ink)]"
              />

              <p className="mt-5 text-base sm:text-lg leading-relaxed text-[var(--ink)] font-medium">
                HealSync AI is an AI-assisted healthcare coordination platform designed to connect patients,
                doctors, verified pharmacies and diagnostic services through an integrated digital healthcare journey.
              </p>

              <p className="mt-4 text-sm sm:text-base leading-relaxed text-[var(--muted)]">
                Outpatient care often breaks down between visits: prescriptions get misplaced, pharmacy coordination
                requires manual chasing, diagnostic reports sit disconnected, and patients miss medication schedules.
                HealSync AI unifies these steps into one auditable workflow where every handoff stays visible.
              </p>

              {/* Why disconnected care breaks vs how HealSync fixes it */}
              <div className="mt-6 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5">
                <p className="hs-font-label text-[11px] font-bold uppercase tracking-[0.14em] text-[var(--accent-coral)]">
                  The Coordination Gap We Solve
                </p>
                <ul className="mt-3 space-y-2">
                  {DISCONNECTED_PAINS.map((pain) => (
                    <li key={pain} className="flex items-start gap-2.5 text-xs sm:text-sm text-[var(--muted)]">
                      <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-[var(--accent-coral)] shrink-0" />
                      <span>{pain}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="mt-6 grid gap-3 sm:grid-cols-2">
                {CONNECTED_PILLARS.map((item) => (
                  <SpotlightCard
                    key={item.title}
                    className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4"
                  >
                    <div className="flex items-center gap-2 text-sm font-bold text-[var(--ink)]">
                      {item.icon}
                      <span>{item.title}</span>
                    </div>
                    <p className="mt-1.5 text-xs leading-relaxed text-[var(--muted)]">{item.desc}</p>
                  </SpotlightCard>
                ))}
              </div>
            </div>

            {/* Interactive Ecosystem Representation */}
            <div className="lg:col-span-6">
              <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 sm:p-7 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-2 pb-4 border-b border-[var(--border)]">
                  <div>
                    <p className="hs-font-label text-[11px] font-bold uppercase tracking-[0.14em] text-[var(--accent-navy)]">
                      HealSync AI Ecosystem Map
                    </p>
                    <h3 className="hs-font-heading text-2xl font-bold text-[var(--ink)] mt-0.5">
                      Explore Each Connected Role
                    </h3>
                  </div>
                  <span className="rounded-full border border-[var(--border)] bg-[var(--surface-muted)] px-3 py-1 text-[11px] font-semibold text-[var(--muted)]">
                    Select a node to inspect
                  </span>
                </div>

                {/* Hub-and-node interactive selector grid */}
                <div className="mt-5 grid grid-cols-2 sm:grid-cols-3 gap-2.5" role="tablist" aria-label="HealSync Ecosystem Roles">
                  {ECOSYSTEM_NODES.map((node) => {
                    const isSelected = node.id === activeNode.id;
                    return (
                      <button
                        key={node.id}
                        type="button"
                        role="tab"
                        aria-selected={isSelected}
                        onClick={() => setActiveId(node.id)}
                        className={`text-left rounded-xl border p-3.5 transition-all cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-navy)] ${
                          isSelected
                            ? "border-[var(--accent-navy)] bg-[var(--surface-muted)] shadow-sm -translate-y-0.5"
                            : "border-[var(--border)] bg-[var(--bg)]/50 hover:border-[var(--accent-green)]/50 hover:bg-[var(--surface-muted)]/50"
                        }`}
                      >
                        <div
                          className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--border)] bg-[var(--surface)]"
                          style={{ color: node.accent }}
                        >
                          {node.icon}
                        </div>
                        <p className="mt-2.5 text-sm font-bold text-[var(--ink)]">{node.label}</p>
                        <p className="text-[11px] text-[var(--muted)] line-clamp-1">{node.shortRole}</p>
                      </button>
                    );
                  })}
                </div>

                {/* Selected Node Detail Card */}
                <div
                  role="tabpanel"
                  className="mt-5 rounded-2xl border border-[var(--border)] bg-[var(--surface-muted)] p-5 transition-all"
                >
                  <div className="flex items-center gap-3">
                    <div
                      className="flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--surface)] border border-[var(--border)]"
                      style={{ color: activeNode.accent }}
                    >
                      {activeNode.icon}
                    </div>
                    <div>
                      <p className="text-base font-bold text-[var(--ink)]">{activeNode.label}</p>
                      <p className="text-xs font-semibold text-[var(--accent-green)]">{activeNode.shortRole}</p>
                    </div>
                  </div>
                  <p className="mt-3 text-sm leading-relaxed text-[var(--ink)]/90">{activeNode.summary}</p>
                  <ul className="mt-3.5 space-y-2 border-t border-[var(--border)] pt-3">
                    {activeNode.controls.map((ctrl) => (
                      <li key={ctrl} className="flex items-start gap-2 text-xs text-[var(--muted)]">
                        <CheckCircle2 className="w-3.5 h-3.5 mt-0.5 text-[var(--accent-green)] shrink-0" />
                        <span>{ctrl}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                {/* Explicit Responsible AI Clinical Boundary Callout */}
                <div className="mt-5 rounded-xl border border-[var(--accent-navy)]/30 bg-[var(--accent-navy)]/8 px-4 py-3 flex items-start gap-3">
                  <ShieldCheck className="w-4 h-4 mt-0.5 text-[var(--accent-navy)] shrink-0" />
                  <p className="text-xs leading-relaxed text-[var(--ink)]">
                    <strong>Clinical Boundary:</strong> AI in HealSync AI assists with coordination, routing,
                    reminders, and structured summaries only. It does <strong>not</strong> diagnose conditions,
                    independently prescribe medication, or replace qualified healthcare professionals.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </FadeContent>
      </div>
    </section>
  );
}
