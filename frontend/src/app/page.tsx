"use client";

import Link from "next/link";
import {
  Activity,
  ArrowRight,
  Bell,
  CheckCircle2,
  FileCheck2,
  HeartPulse,
  Microscope,
  Pill,
  ShieldCheck,
  Stethoscope,
  UserRound,
} from "lucide-react";
import { FadeContent, LightRays, ShinyText, SplitText, SpotlightCard } from "@/components/ReactBits";

const JOURNEY = [
  {
    step: "01",
    title: "Emergency Triage Gate",
    desc: "Deterministic red-flag screening runs before any AI call, immediately surfacing 112 escalation and alerting emergency contacts.",
    icon: <ShieldCheck className="w-5 h-5 text-teal-600" />,
  },
  {
    step: "02",
    title: "Smart Doctor Matching",
    desc: "Ranks available doctors using specialization, location, language preference, urgency, and current workload.",
    icon: <Stethoscope className="w-5 h-5 text-teal-600" />,
  },
  {
    step: "03",
    title: "Consultation & Versioned Rx",
    desc: "Supports OPD and teleconsultation with immutable, versioned digital prescriptions issued solely by the treating doctor.",
    icon: <FileCheck2 className="w-5 h-5 text-teal-600" />,
  },
  {
    step: "04",
    title: "Pharmacy & Delivery Tracking",
    desc: "Validated stock decrements, role-scoped email dispatches, and full fulfilment timelines from confirmed to delivered.",
    icon: <Pill className="w-5 h-5 text-teal-600" />,
  },
  {
    step: "05",
    title: "Home Diagnostics Network",
    desc: "Matches available lab technicians by area with private PDF/image report uploads and authorized verification.",
    icon: <Microscope className="w-5 h-5 text-teal-600" />,
  },
  {
    step: "06",
    title: "Adherence, Voice & Recovery",
    desc: "Automated appointment, OPD, and dose reminders with YES/NO tracking, Hindi/English neural voice follow-up, and check-ins.",
    icon: <Bell className="w-5 h-5 text-teal-600" />,
  },
];

const PORTALS = [
  { role: "Patient", desc: "Appointments, prescriptions, adherence, voice reminders, reports & emergency support.", href: "/login", icon: <UserRound className="w-5 h-5" /> },
  { role: "Doctor", desc: "Assigned patients, clinical notes, versioned prescriptions, test orders & alerts.", href: "/login", icon: <Stethoscope className="w-5 h-5" /> },
  { role: "Pharmacist", desc: "Medicine inventory CRUD, low-stock alerts, order queue & delivery updates.", href: "/login", icon: <Pill className="w-5 h-5" /> },
  { role: "Lab Technician", desc: "Service-area availability, home collections & verified report uploads.", href: "/login", icon: <Microscope className="w-5 h-5" /> },
  { role: "Admin", desc: "Account CRUD, Run Agent check, self-healing, global audit log & impact.", href: "/login", icon: <HeartPulse className="w-5 h-5" /> },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-[#f8fafc] text-[#0f172a]">
      {/* Dark Obsidian Hero with React Bits LightRays */}
      <div className="relative bg-[#0b1120] text-white overflow-hidden">
        <LightRays />

        <header className="relative z-20 mx-auto flex h-20 max-w-7xl items-center justify-between px-6">
          <Link href="/" className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-teal-500 to-sky-500 text-white shadow-sm">
              <Activity className="h-5 w-5" />
            </span>
            <span className="text-base font-bold tracking-tight text-white">HealSync AI</span>
          </Link>

          <nav className="hidden md:flex items-center gap-1 rounded-full border border-white/15 bg-white/5 px-2 py-1.5 backdrop-blur-md text-xs font-medium text-slate-200">
            <a href="#workflow" className="rounded-full px-3.5 py-1.5 hover:bg-white/10 hover:text-white transition-colors">Workflow</a>
            <a href="#portals" className="rounded-full px-3.5 py-1.5 hover:bg-white/10 hover:text-white transition-colors">Portals</a>
            <Link href="/login" className="rounded-full px-3.5 py-1.5 hover:bg-white/10 hover:text-white transition-colors">Demo Access</Link>
          </nav>

          <div className="flex items-center gap-3">
            <Link href="/login" className="rounded-lg border border-white/20 bg-white/5 px-4 py-2 text-xs font-semibold text-white hover:bg-white/10 transition-colors">
              Sign in
            </Link>
            <Link href="/register" className="rounded-lg bg-teal-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-teal-400 transition-colors">
              Get started
            </Link>
          </div>
        </header>

        <section className="relative z-10 mx-auto max-w-7xl px-6 pt-16 pb-24 sm:pt-24 sm:pb-32">
          <div className="max-w-3xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-teal-400/30 bg-teal-500/10 px-3.5 py-1 text-xs font-semibold">
              <ShieldCheck className="h-3.5 w-3.5 text-teal-300" />
              <ShinyText>Multi-Agent Continuity of Care Platform</ShinyText>
            </div>

            <SplitText
              text="Healthcare that stays connected after the consultation."
              className="mt-7 text-4xl sm:text-6xl lg:text-7xl font-bold tracking-tight leading-[1.05] text-white"
              delay={40}
            />

            <p className="mt-6 max-w-2xl text-base sm:text-lg leading-relaxed text-slate-300">
              HealSync AI unifies patients, doctors, pharmacies, lab technicians, and emergency response in
              one audited workspace—powered by proposal-only AI agents, deterministic clinical rules,
              email reminders, and neural voice follow-ups.
            </p>

            <div className="mt-9 flex flex-wrap items-center gap-3">
              <Link
                href="/login"
                className="inline-flex items-center gap-2 rounded-xl bg-white px-6 py-3 text-sm font-bold text-slate-950 hover:bg-slate-100 transition-colors shadow-lg"
              >
                Launch Workspace
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                href="/register"
                className="inline-flex items-center gap-2 rounded-xl border border-white/25 bg-white/5 px-6 py-3 text-sm font-semibold text-white hover:bg-white/10 transition-colors"
              >
                Register as Patient
              </Link>
            </div>

            <div className="mt-14 grid gap-6 sm:grid-cols-3 border-t border-white/10 pt-8 max-w-2xl">
              <div>
                <div className="text-2xl font-bold text-white">6 Sub-Agents</div>
                <div className="text-xs text-slate-400 mt-1">Proposal-only coordination</div>
              </div>
              <div>
                <div className="text-2xl font-bold text-white">5 Role Portals</div>
                <div className="text-xs text-slate-400 mt-1">Server-side RBAC enforced</div>
              </div>
              <div>
                <div className="text-2xl font-bold text-white">12+ Core Tables</div>
                <div className="text-xs text-slate-400 mt-1">SQLite / PostgreSQL ready</div>
              </div>
            </div>
          </div>
        </section>
      </div>

      {/* Continuous Care Workflow */}
      <section id="workflow" className="mx-auto max-w-7xl px-6 py-24">
        <FadeContent>
          <div className="max-w-2xl">
            <h2 className="text-3xl sm:text-4xl font-bold tracking-tight text-slate-900">
              One continuous clinical workflow
            </h2>
            <p className="mt-3 text-base text-slate-600">
              Every step writes real persisted records through FastAPI with deterministic safety validation and full audit logging.
            </p>
          </div>
        </FadeContent>

        <div className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {JOURNEY.map((item, idx) => (
            <FadeContent key={item.step} delay={idx * 0.04}>
              <SpotlightCard className="p-6 h-full">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-bold text-teal-700 bg-teal-50 border border-teal-100 rounded-md px-2 py-0.5">
                    {item.step}
                  </span>
                  {item.icon}
                </div>
                <h3 className="mt-4 text-lg font-bold text-slate-900">{item.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">{item.desc}</p>
              </SpotlightCard>
            </FadeContent>
          ))}
        </div>
      </section>

      {/* Role Portals */}
      <section id="portals" className="border-t border-slate-200 bg-white">
        <div className="mx-auto max-w-7xl px-6 py-24">
          <div className="max-w-2xl">
            <h2 className="text-3xl sm:text-4xl font-bold tracking-tight text-slate-900">
              Dedicated workspaces for every care role
            </h2>
            <p className="mt-3 text-base text-slate-600">
              Each account includes a one-click <span className="font-semibold text-slate-900">Run Demo</span> check, and Admin includes <span className="font-semibold text-slate-900">Run Agent Workflow</span>.
            </p>
          </div>

          <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {PORTALS.map((p) => (
              <Link
                key={p.role}
                href={p.href}
                className="hs-card p-5 flex flex-col justify-between gap-5 hover:border-teal-500/60 hover:shadow-md transition-all"
              >
                <div>
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-900 text-white">
                    {p.icon}
                  </div>
                  <h3 className="mt-4 text-base font-bold text-slate-900">{p.role}</h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-600">{p.desc}</p>
                </div>
                <span className="inline-flex items-center gap-1 text-xs font-bold text-teal-700">
                  Open portal <ArrowRight className="h-3.5 w-3.5" />
                </span>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="bg-[#0b1120] text-slate-400 border-t border-slate-800">
        <div className="mx-auto flex max-w-7xl flex-col sm:flex-row items-start sm:items-center justify-between gap-4 px-6 py-8 text-xs">
          <div className="flex items-center gap-2 text-white font-semibold">
            <CheckCircle2 className="h-4 w-4 text-teal-400" />
            HealSync AI — End-to-End Continuity of Care Platform
          </div>
          <div>Demo mode uses fictional clinical records. For emergencies, call 112.</div>
        </div>
      </footer>
    </div>
  );
}
