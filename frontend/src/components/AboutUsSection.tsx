"use client";

import React, { useState } from "react";
import {
  Compass,
  Eye,
  HeartHandshake,
  Layers,
  Lock,
  ShieldCheck,
  Sparkles,
  Target,
  UserCheck,
  Workflow,
} from "lucide-react";
import { FadeContent, SplitText, SpotlightCard } from "@/components/ReactBits";

const STORY_TABS = [
  {
    id: "story",
    label: "Our Story",
    icon: <Compass className="w-4 h-4" />,
    title: "Why HealSync AI Exists",
    body: "HealSync AI began as an integrated healthcare coordination project focused on solving a clear everyday gap: clinical care does not end when a patient steps out of an appointment. Keeping consultations, digital prescriptions, optional pharmacy delivery, diagnostic tests, and medicine reminders aligned in one reliable system helps patients and care teams stay coordinated.",
  },
  {
    id: "problem",
    label: "The Problem We Address",
    icon: <Layers className="w-4 h-4" />,
    title: "Fixing Fragmented Outpatient Care",
    body: "Patients frequently navigate disconnected medical reports, uncoordinated clinic and diagnostic follow-ups, unclear prescription fulfilment options, and missed medication schedules. Providers and pharmacies simultaneously lack a clean, permissioned channel to act without creating privacy risks or notification fatigue.",
  },
  {
    id: "approach",
    label: "Our Approach",
    icon: <Workflow className="w-4 h-4" />,
    title: "Human Authority Backed by Deterministic Workflows",
    body: "HealSync AI combines patient-focused interface design, deterministic state rules, AI-assisted background coordination, and Admin-verified healthcare partners. Doctors remain sole clinical authorities on prescriptions, patients explicitly decide whether pharmacies receive an order, and Admins physically verify clinical and pharmacy partners before activation.",
  },
];

const CORE_PRINCIPLES = [
  {
    icon: <HeartHandshake className="w-5 h-5 text-[var(--accent-coral)]" />,
    title: "Patient-first experience",
    desc: "Clear consent controls, plain-language updates, and full ownership over whether to share prescriptions with pharmacies.",
  },
  {
    icon: <Sparkles className="w-5 h-5 text-[var(--accent-navy)]" />,
    title: "Responsible AI",
    desc: "Proposal-only agent coordination constrained by deterministic business and role-permission checks.",
  },
  {
    icon: <Lock className="w-5 h-5 text-[var(--accent-green)]" />,
    title: "Data privacy",
    desc: "Strict server-side RBAC, patient-scoped data access, and role-governed email routing without leaking clinical notes.",
  },
  {
    icon: <Eye className="w-5 h-5 text-[var(--accent-yellow)]" />,
    title: "Transparency",
    desc: "Every consultation, prescription consent choice, pharmacy dispatch stage, and adherence response carries an auditable trail.",
  },
  {
    icon: <ShieldCheck className="w-5 h-5 text-[var(--accent-green)]" />,
    title: "Verified healthcare partners",
    desc: "Doctors and pharmacies undergo Admin physical credential verification and in-person interview records before activation.",
  },
  {
    icon: <UserCheck className="w-5 h-5 text-[var(--accent-navy)]" />,
    title: "Better healthcare coordination",
    desc: "One synchronized journey bridging consultations, labs, medication reminders, and scheduled follow-ups.",
  },
];

export default function AboutUsSection() {
  const [selectedTab, setSelectedTab] = useState(STORY_TABS[0].id);
  const currentTab = STORY_TABS.find((t) => t.id === selectedTab) || STORY_TABS[0];

  return (
    <section id="about-us" className="scroll-mt-24 py-24 bg-[var(--bg)]">
      <div className="mx-auto max-w-7xl px-6">
        <FadeContent>
          {/* Editorial Header */}
          <div className="max-w-3xl">
            <p className="hs-font-label text-xs font-bold uppercase tracking-[0.16em] text-[var(--accent-navy)]">
              About Us
            </p>
            <SplitText
              as="h2"
              text="Designed Around Connected, Accountable Care"
              className="hs-font-heading mt-2 text-4xl sm:text-5xl font-bold tracking-tight text-[var(--ink)]"
            />
            <p className="hs-font-desc mt-4 text-lg leading-relaxed text-[var(--muted)]">
              Built to bring structure, verified partner accountability, and calm digital coordination to every step
              after consultation.
            </p>
          </div>

          {/* Interactive Story / Problem / Approach + Mission & Vision Split */}
          <div className="mt-12 grid gap-8 lg:grid-cols-12">
            {/* Left: Interactive Editorial Narrative Panel */}
            <div className="lg:col-span-7 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 sm:p-8 flex flex-col justify-between">
              <div>
                <div className="flex flex-wrap gap-2" role="tablist" aria-label="About HealSync narrative sections">
                  {STORY_TABS.map((tab) => {
                    const active = tab.id === currentTab.id;
                    return (
                      <button
                        key={tab.id}
                        type="button"
                        role="tab"
                        aria-selected={active}
                        onClick={() => setSelectedTab(tab.id)}
                        className={`inline-flex items-center gap-2 rounded-full border px-4 py-2 text-xs font-bold transition-all cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-navy)] ${
                          active
                            ? "border-[var(--accent-navy)] bg-[var(--accent-navy)] text-white shadow-sm"
                            : "border-[var(--border)] bg-[var(--surface-muted)] text-[var(--ink)] hover:border-[var(--accent-navy)]/50"
                        }`}
                      >
                        {tab.icon}
                        <span>{tab.label}</span>
                      </button>
                    );
                  })}
                </div>

                <div role="tabpanel" className="mt-7">
                  <p className="hs-font-label text-[11px] font-bold uppercase tracking-[0.14em] text-[var(--accent-green)]">
                    {currentTab.label}
                  </p>
                  <h3 className="hs-font-heading mt-1.5 text-3xl font-bold text-[var(--ink)]">
                    {currentTab.title}
                  </h3>
                  <p className="mt-4 text-sm sm:text-base leading-relaxed text-[var(--muted)]">
                    {currentTab.body}
                  </p>
                </div>
              </div>

              {/* Compact Visual Trio of all 3 narrative pillars for scannability */}
              <div className="mt-8 grid gap-3 sm:grid-cols-3 border-t border-[var(--border)] pt-6">
                <div>
                  <p className="text-xs font-bold text-[var(--ink)]">Our Story</p>
                  <p className="mt-1 text-[11px] leading-relaxed text-[var(--muted)]">
                    Created as an integrated healthcare continuity platform unifying fragmented care tasks.
                  </p>
                </div>
                <div>
                  <p className="text-xs font-bold text-[var(--ink)]">The Problem We Address</p>
                  <p className="mt-1 text-[11px] leading-relaxed text-[var(--muted)]">
                    Disconnected records, opaque prescription fulfilment, and missed adherence follow-ups.
                  </p>
                </div>
                <div>
                  <p className="text-xs font-bold text-[var(--ink)]">Our Approach</p>
                  <p className="mt-1 text-[11px] leading-relaxed text-[var(--muted)]">
                    Patient-focused design + deterministic workflows + verified partners.
                  </p>
                </div>
              </div>
            </div>

            {/* Right: Mission & Vision Stack */}
            <div className="lg:col-span-5 flex flex-col gap-5">
              <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 sm:p-7 flex-1">
                <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--accent-green)]/12 text-[var(--accent-green)]">
                  <Target className="w-5 h-5" />
                </div>
                <p className="hs-font-label mt-4 text-[11px] font-bold uppercase tracking-[0.14em] text-[var(--accent-green)]">
                  Our Mission
                </p>
                <h3 className="hs-font-heading mt-1 text-2xl font-bold text-[var(--ink)]">
                  Connected &amp; Accessible Care
                </h3>
                <p className="mt-2.5 text-sm leading-relaxed text-[var(--muted)]">
                  Make healthcare coordination more connected, accessible and organized through responsible digital
                  technology.
                </p>
              </div>

              <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 sm:p-7 flex-1">
                <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--accent-navy)]/12 text-[var(--accent-navy)]">
                  <Compass className="w-5 h-5" />
                </div>
                <p className="hs-font-label mt-4 text-[11px] font-bold uppercase tracking-[0.14em] text-[var(--accent-navy)]">
                  Our Vision
                </p>
                <h3 className="hs-font-heading mt-1 text-2xl font-bold text-[var(--ink)]">
                  Unified Healthcare Ecosystem
                </h3>
                <p className="mt-2.5 text-sm leading-relaxed text-[var(--muted)]">
                  Build an integrated healthcare ecosystem that simplifies interactions between patients and healthcare
                  service providers.
                </p>
              </div>
            </div>
          </div>

          {/* Core Principles Grid */}
          <div className="mt-14">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <p className="hs-font-label text-xs font-bold uppercase tracking-[0.14em] text-[var(--accent-green)]">
                  Our Core Principles
                </p>
                <h3 className="hs-font-heading mt-1 text-2xl sm:text-3xl font-bold text-[var(--ink)]">
                  What Guides Every Workflow
                </h3>
              </div>
            </div>

            <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {CORE_PRINCIPLES.map((principle) => (
                <SpotlightCard
                  key={principle.title}
                  className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6 transition-all hover:border-[var(--accent-green)]/50"
                >
                  <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]">
                    {principle.icon}
                  </div>
                  <h4 className="mt-4 text-base font-bold text-[var(--ink)]">{principle.title}</h4>
                  <p className="mt-1.5 text-xs sm:text-sm leading-relaxed text-[var(--muted)]">
                    {principle.desc}
                  </p>
                </SpotlightCard>
              ))}
            </div>
          </div>
        </FadeContent>
      </div>
    </section>
  );
}
