"use client";

import Link from "next/link";
import {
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
import { useState } from "react";
import { FadeContent, ShinyText, SplitText, SpotlightCard } from "@/components/ReactBits";
import StaggeredMenu from "@/components/StaggeredMenu";
import ReflectiveCard from "@/components/ReflectiveCard";
import { BrutalButton, DialLoader, MorphButton, NeonSwitch } from "@/components/UiverseElements";
import WorkflowShowcase from "@/components/WorkflowShowcase";
import DepthText from "@/components/DepthText";

const MENU_ITEMS = [
  { label: "Home", ariaLabel: "Go to home", link: "#top" },
  { label: "Workflow", ariaLabel: "See clinical workflow", link: "#workflow" },
  { label: "Portals", ariaLabel: "Explore role portals", link: "#portals" },
  { label: "Sign In", ariaLabel: "Sign in to HealSync AI", link: "/login" },
  { label: "Register", ariaLabel: "Create patient account", link: "/register" },
];

const SOCIAL_ITEMS = [
  { label: "Patient Portal", link: "/patient" },
  { label: "Doctor Portal", link: "/doctor" },
  { label: "Pharmacy", link: "/pharmacy" },
  { label: "Admin", link: "/admin" },
];

const JOURNEY = [
  {
    step: "01",
    title: "Emergency Triage Gate",
    desc: "Deterministic red-flag screening runs before any AI call, immediately surfacing 112 escalation and alerting emergency contacts.",
    icon: <ShieldCheck className="w-5 h-5 text-[#e05a47]" />,
    badgeCls: "text-[#c44533] bg-[#e05a47]/12 border-[#e05a47]/25",
  },
  {
    step: "02",
    title: "Smart Doctor Matching",
    desc: "Ranks available doctors using specialization, location, language preference, urgency, and current workload.",
    icon: <Stethoscope className="w-5 h-5 text-[#2e8b67]" />,
    badgeCls: "text-[#1f6a4d] bg-[#2e8b67]/12 border-[#2e8b67]/25",
  },
  {
    step: "03",
    title: "Consultation & Versioned Rx",
    desc: "Supports OPD and teleconsultation with immutable, versioned digital prescriptions issued solely by the treating doctor.",
    icon: <FileCheck2 className="w-5 h-5 text-[#c69214]" />,
    badgeCls: "text-[#8f6809] bg-[#e6b43c]/18 border-[#e6b43c]/35",
  },
  {
    step: "04",
    title: "Pharmacy & Delivery Tracking",
    desc: "Validated stock decrements, role-scoped email dispatches, and full fulfilment timelines from confirmed to delivered.",
    icon: <Pill className="w-5 h-5 text-[#1b3b6f]" />,
    badgeCls: "text-[#1b3b6f] bg-[#1b3b6f]/10 border-[#1b3b6f]/25",
  },
  {
    step: "05",
    title: "Home Diagnostics Network",
    desc: "Matches available lab technicians by area with private PDF/image report uploads and authorized verification.",
    icon: <Microscope className="w-5 h-5 text-[#c69214]" />,
    badgeCls: "text-[#8f6809] bg-[#e6b43c]/18 border-[#e6b43c]/35",
  },
  {
    step: "06",
    title: "Adherence, Voice & Recovery",
    desc: "Automated appointment, OPD, and dose reminders with YES/NO tracking, Hindi/English neural voice follow-up, and check-ins.",
    icon: <Bell className="w-5 h-5 text-[#1b3b6f]" />,
    badgeCls: "text-[#1b3b6f] bg-[#1b3b6f]/10 border-[#1b3b6f]/25",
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
  const [pulseActive, setPulseActive] = useState(true);

  return (
    <div id="top" className="min-h-screen bg-[#faf8f5] text-[#0f172a]">
      {/* React Bits StaggeredMenu anchored on the LEFT */}
      <StaggeredMenu
        position="left"
        items={MENU_ITEMS}
        socialItems={SOCIAL_ITEMS}
        displaySocials={true}
        displayItemNumbering={true}
        colors={["#0f172a", "#2e8b67", "#e6b43c"]}
        accentColor="#e05a47"
        menuButtonColor="#faf8f5"
        openMenuButtonColor="#ffffff"
        changeMenuColorOnOpen={true}
        logoLabel="HealSync AI"
        isFixed={true}
        onMenuOpen={() => {}}
        onMenuClose={() => {}}
      />

      {/* Warm Ivory & Terracotta Coral Editorial Hero */}
      <div className="relative bg-[#faf8f5] text-[#0f172a] overflow-hidden border-b border-[#e5dfd5]">
        {/* Soft warm editorial radial glows (coral, navy blue, minimal sage green, soft yellow) */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 -right-24 h-[460px] w-[460px] rounded-full bg-[#e05a47]/10 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-24 right-1/4 h-[380px] w-[380px] rounded-full bg-[#1b3b6f]/12 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -bottom-20 -left-20 h-[360px] w-[360px] rounded-full bg-[#2e8b67]/10 blur-3xl"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute top-16 left-1/3 h-[260px] w-[260px] rounded-full bg-[#e6b43c]/12 blur-3xl"
        />

        {/* Subtle NeonSwitch grid backdrop */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-12 bottom-10 opacity-[0.12] flex flex-col gap-6 rotate-[-12deg] z-0"
        >
          <NeonSwitch checked={pulseActive} onChange={setPulseActive} label="Background ambient switch 1" large />
          <div className="ml-12">
            <NeonSwitch checked={!pulseActive} onChange={(v) => setPulseActive(!v)} label="Background ambient switch 2" large />
          </div>
          <NeonSwitch checked={pulseActive} onChange={setPulseActive} label="Background ambient switch 3" large />
        </div>

        <section className="relative z-10 mx-auto max-w-7xl px-6 pt-32 pb-24 sm:pt-36 sm:pb-28">
          <div className="grid gap-12 lg:grid-cols-12 lg:items-center">
            <div className="lg:col-span-7">
              <div className="inline-flex items-center gap-2 rounded-full border border-[#e05a47]/35 bg-[#e05a47]/10 px-3.5 py-1 text-xs font-semibold">
                <ShieldCheck className="h-3.5 w-3.5 text-[#e05a47]" />
                <ShinyText>Multi-Agent Continuity of Care Platform</ShinyText>
              </div>

              <div className="mt-5 mb-2">
                <DepthText
                  text="HealSync AI"
                  layers={20}
                  depth={1.6}
                  faceColor="#0f172a"
                  depthColor="#e05a47"
                  hoverPush={0.5}
                  fontSize="clamp(2.4rem, 5.2vw, 4rem)"
                  tilt={6}
                />
              </div>

              <SplitText
                text="Healthcare that stays connected after the consultation."
                className="mt-4 text-3xl sm:text-4xl lg:text-5xl font-bold tracking-tight leading-[1.08] text-[#0f172a]"
                delay={36}
              />

              <p className="mt-6 max-w-2xl text-base sm:text-lg leading-relaxed text-[#4f5866]">
                HealSync AI unifies patients, doctors, pharmacies, lab technicians, and emergency response in
                one audited workspace—powered by proposal-only AI agents, deterministic clinical rules,
                email reminders, and neural voice follow-ups.
              </p>

              <div className="mt-9 flex flex-wrap items-center gap-6">
                <BrutalButton href="/login" label="Start Care" hoverLabel="HealSync AI" />
                <MorphButton href="/register" label="Launch" />
              </div>

              <div className="mt-12 grid gap-6 sm:grid-cols-3 border-t border-[#e5dfd5] pt-8 max-w-2xl">
                <div>
                  <div className="text-2xl font-bold text-[#0f172a]">6 Sub-Agents</div>
                  <div className="text-xs text-[#5c6470] mt-1">Proposal-only coordination</div>
                </div>
                <div>
                  <div className="text-2xl font-bold text-[#0f172a]">5 Role Portals</div>
                  <div className="text-xs text-[#5c6470] mt-1">Server-side RBAC enforced</div>
                </div>
                <div className="flex items-center gap-3">
                  <NeonSwitch
                    checked={pulseActive}
                    onChange={setPulseActive}
                    label="Toggle Continuity Pulse Preview"
                  />
                  <div className="text-xs font-semibold text-[#5c6470]">
                    Pulse {pulseActive ? "ON" : "OFF"}
                  </div>
                </div>
              </div>
            </div>

            {/* React Bits ReflectiveCard in Deep Navy & Terracotta Coral */}
            <div className="lg:col-span-5 flex flex-col items-center lg:items-end gap-4">
              <ReflectiveCard
                name="Aarav Sharma"
                role="HealSync Continuity Passport"
                badge="Verified Patient"
                status={pulseActive ? "Pulse Active" : "Standby"}
                statusColor={pulseActive ? "#2e8b67" : "#e6b43c"}
                idLabel="Passport ID"
                idValue="HS-P001-2026"
                theme="dark"
                tint="#e05a47"
                metalness={0.85}
                roughness={0.3}
                shine={1.15}
                glare={0.55}
                width={310}
                height={390}
                radius={24}
              />
            </div>
          </div>
        </section>
      </div>

      {/* Interactive End-to-End Workflow Showcase (Open-Up Hover Accordion) */}
      <section id="workflow" className="mx-auto max-w-7xl px-6 py-24 bg-[#faf8f5]">
        <FadeContent>
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-10">
            <div className="max-w-2xl">
              <div className="inline-flex items-center gap-2 rounded-full border border-[#1b3b6f]/25 bg-[#1b3b6f]/8 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-[#1b3b6f] mb-4">
                Interactive 8-Stage Architecture
              </div>
              <div className="mb-3">
                <DepthText
                  text="Workflow"
                  layers={18}
                  depth={1.5}
                  faceColor="#0f172a"
                  depthColor="#2e8b67"
                  hoverPush={0.45}
                  fontSize="clamp(2.2rem, 4.6vw, 3.6rem)"
                  tilt={5.5}
                />
              </div>
              <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#0f172a]">
                Hover to explore the entire workflow
              </h2>
              <p className="mt-3 text-base text-[#5c6470]">
                Every stage connects real backend agents, deterministic safety rules, persisted records, and full audit logging—from emergency triage to recovery.
              </p>
            </div>
          </div>
        </FadeContent>

        <WorkflowShowcase />

        <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {JOURNEY.map((item, idx) => (
            <FadeContent key={item.step} delay={idx * 0.04}>
              <SpotlightCard className="p-6 h-full bg-white border border-[#e5dfd5] shadow-sm">
                <div className="flex items-center justify-between">
                  <span className={`font-mono text-xs font-bold border rounded-md px-2 py-0.5 ${item.badgeCls}`}>
                    {item.step}
                  </span>
                  {item.icon}
                </div>
                <h3 className="mt-4 text-lg font-bold text-[#0f172a]">{item.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-[#5c6470]">{item.desc}</p>
              </SpotlightCard>
            </FadeContent>
          ))}
        </div>
      </section>

      {/* Role Portals */}
      <section id="portals" className="border-t border-[#e5dfd5] bg-[#f1ede6]">
        <div className="mx-auto max-w-7xl px-6 py-24">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-6">
            <div className="max-w-2xl">
              <div className="mb-3">
                <DepthText
                  text="5 Portals"
                  layers={18}
                  depth={1.5}
                  faceColor="#1b3b6f"
                  depthColor="#e6b43c"
                  hoverPush={0.45}
                  fontSize="clamp(2.2rem, 4.6vw, 3.6rem)"
                  tilt={5.5}
                />
              </div>
              <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-[#0f172a]">
                Dedicated workspaces for every care role
              </h2>
              <p className="mt-3 text-base text-[#5c6470]">
                Each account includes a one-click <span className="font-semibold text-[#0f172a]">Run Demo</span> check, and Admin includes <span className="font-semibold text-[#0f172a]">Run Agent Workflow</span>.
              </p>
            </div>
            <div className="scale-90 origin-right hidden lg:block">
              <DialLoader label="Multi-Agent Engine Ready" />
            </div>
          </div>

          <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {PORTALS.map((p) => (
              <Link
                key={p.role}
                href={p.href}
                className="rounded-2xl bg-white border border-[#e5dfd5] p-5 flex flex-col justify-between gap-5 hover:border-[#e05a47] hover:shadow-md transition-all"
              >
                <div>
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#1b3b6f] text-[#faf8f5]">
                    {p.icon}
                  </div>
                  <h3 className="mt-4 text-base font-bold text-[#0f172a]">{p.role}</h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-[#5c6470]">{p.desc}</p>
                </div>
                <span className="inline-flex items-center gap-1 text-xs font-bold text-[#e05a47]">
                  Open portal <ArrowRight className="h-3.5 w-3.5" />
                </span>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* Pre-Footer DepthText Banner */}
      <section className="bg-[#122647] border-t border-[#1b3b6f] py-16 px-6">
        <div className="mx-auto max-w-7xl flex flex-col lg:flex-row items-center justify-between gap-8">
          <div className="text-center lg:text-left">
            <DepthText
              text="Connected Care"
              layers={22}
              depth={1.7}
              faceColor="#faf8f5"
              depthColor="#e05a47"
              hoverPush={0.5}
              float
              fontSize="clamp(2.2rem, 5.2vw, 4rem)"
              tilt={6}
            />
            <p className="mt-4 text-sm text-[#c7d2e5] max-w-xl">
              From deterministic emergency triage to versioned prescriptions, voice reminders, and full audit trails—explore every portal live.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-5">
            <BrutalButton href="/login" label="Open Portal" hoverLabel="Let's Go" />
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="bg-[#0f172a] text-[#c7d2e5] border-t border-[#1e293b]">
        <div className="mx-auto flex max-w-7xl flex-col sm:flex-row items-start sm:items-center justify-between gap-4 px-6 py-8 text-xs">
          <div className="flex items-center gap-2 text-[#faf8f5] font-semibold">
            <CheckCircle2 className="h-4 w-4 text-[#2e8b67]" />
            HealSync AI — End-to-End Continuity of Care Platform
          </div>
          <div>Demo mode uses fictional clinical records. For emergencies, call 112.</div>
        </div>
      </footer>
    </div>
  );
}
