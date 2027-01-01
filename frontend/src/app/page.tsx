"use client";

import Link from "next/link";
import {
  ArrowRight,
  Bell,
  CalendarCheck,
  CheckCircle2,
  FileCheck2,
  HeartPulse,
  Microscope,
  Pill,
  ShieldCheck,
  Stethoscope,
  UserRound,
} from "lucide-react";
import { useEffect, useState } from "react";
import { FadeContent, ShinyText, SplitText, SpotlightCard } from "@/components/ReactBits";
import StaggeredMenu from "@/components/StaggeredMenu";
import ReflectiveCard from "@/components/ReflectiveCard";
import { BrutalButton, DialLoader, MorphButton, NeonSwitch } from "@/components/UiverseElements";
import WorkflowShowcase from "@/components/WorkflowShowcase";
import HealSyncWorkflowRelay from "@/components/HealSyncWorkflowRelay";
import WhatIsHealSyncSection from "@/components/WhatIsHealSyncSection";
import AboutUsSection from "@/components/AboutUsSection";
import FeedbackSection from "@/components/FeedbackSection";
import FAQSection from "@/components/FAQSection";
import DepthText from "@/components/DepthText";
import { ThemeToggle } from "@/components/ThemeProvider";
import Antigravity from "@/components/Antigravity";
import TextLoop from "@/components/TextLoop";
import FlipCard from "@/components/FlipCard";

const NAV_SECTIONS = [
  { id: "top", label: "Home", href: "#top" },
  { id: "what-is-healsync", label: "What is HealSync AI?", href: "#what-is-healsync" },
  { id: "about-us", label: "About Us", href: "#about-us" },
  { id: "how-it-works", label: "How It Works", href: "#how-it-works" },
  { id: "features", label: "Features", href: "#features" },
  { id: "feedback", label: "Feedback", href: "#feedback" },
  { id: "faqs", label: "FAQs", href: "#faqs" },
];

const MENU_ITEMS = [
  { label: "Home", ariaLabel: "Go to home", link: "#top" },
  { label: "What is HealSync AI?", ariaLabel: "Learn what HealSync AI is", link: "#what-is-healsync" },
  { label: "About Us", ariaLabel: "Read our story, mission, and principles", link: "#about-us" },
  { label: "How It Works", ariaLabel: "See clinical workflow", link: "#how-it-works" },
  { label: "Features", ariaLabel: "Explore platform features", link: "#features" },
  { label: "Feedback", ariaLabel: "Submit or read feedback", link: "#feedback" },
  { label: "FAQs", ariaLabel: "Read frequently asked questions", link: "#faqs" },
  { label: "Login / Register", ariaLabel: "Sign in or register for HealSync AI", link: "/login" },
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
    title: "Admin-Verified Onboarding",
    desc: "Doctors and pharmacies undergo physical credential verification and an in-person interview before Admin activates their account.",
    icon: <ShieldCheck className="w-5 h-5 text-[#e05a47]" />,
    badgeCls: "text-[#c44533] bg-[#e05a47]/12 border-[#e05a47]/25",
  },
  {
    step: "02",
    title: "Smart Doctor Matching",
    desc: "Ranks verified doctors using specialization, location, language preference, urgency, and current slot workload.",
    icon: <Stethoscope className="w-5 h-5 text-[#2e8b67]" />,
    badgeCls: "text-[#1f6a4d] bg-[#2e8b67]/12 border-[#2e8b67]/25",
  },
  {
    step: "03",
    title: "Prescription & Patient Consent",
    desc: "After a doctor confirms a prescription, the patient receives a secure email to APPROVE or DENY HealSync pharmacy fulfilment.",
    icon: <FileCheck2 className="w-5 h-5 text-[#c69214]" />,
    badgeCls: "text-[#8f6809] bg-[#e6b43c]/18 border-[#e6b43c]/35",
  },
  {
    step: "04",
    title: "Verified Pharmacy Fulfilment",
    desc: "Only after patient approval are prescriptions shared with Admin-verified pharmacies with tracked order status through delivery.",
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
    title: "Smart Reminders & Recovery",
    desc: "Morning, afternoon, and evening medicine reminders with Taken / Not Taken / Remind Later / Need Help tracking and voice follow-up.",
    icon: <Bell className="w-5 h-5 text-[#1b3b6f]" />,
    badgeCls: "text-[#1b3b6f] bg-[#1b3b6f]/10 border-[#1b3b6f]/25",
  },
];

const PORTALS = [
  {
    role: "Patient",
    desc: "Appointments, prescriptions, pharmacy consent, smart reminders, voice nudges & lab reports.",
    href: "/login",
    icon: <UserRound className="w-5 h-5" />,
    accent: "#e05a47",
    highlights: ["Consent-first pharmacy choice", "Morning/evening dose reminders", "Voice check-ins & CBC uploads"],
  },
  {
    role: "Doctor",
    desc: "Assigned patients, clinical notes, versioned prescriptions, test orders & follow-up alerts.",
    href: "/login",
    icon: <Stethoscope className="w-5 h-5" />,
    accent: "#2e8b67",
    highlights: ["Verified clinician console", "Versioned digital prescriptions", "Missed-dose text alerts"],
  },
  {
    role: "Pharmacist",
    desc: "Verified inventory CRUD, low-stock alerts, approved order queue & delivery updates.",
    href: "/login",
    icon: <Pill className="w-5 h-5" />,
    accent: "#1b3b6f",
    highlights: ["Patient-approved Rx queue", "Live inventory & reorder alerts", "Step-by-step dispatch tracking"],
  },
  {
    role: "Lab Technician",
    desc: "Service-area availability, home collections & verified report uploads.",
    href: "/login",
    icon: <Microscope className="w-5 h-5" />,
    accent: "#e6b43c",
    highlights: ["Area-matched home visits", "Gliding status workflow", "Secure PDF report delivery"],
  },
  {
    role: "Admin",
    desc: "Doctor/pharmacy verification, interview records, Run Agent check, audit log & impact.",
    href: "/login",
    icon: <HeartPulse className="w-5 h-5" />,
    accent: "#e05a47",
    highlights: ["Physical verification onboarding", "Email permission matrix", "Online / Ollama LLM toggle"],
  },
];

export default function LandingPage() {
  const [pulseActive, setPulseActive] = useState(true);
  const [activeSection, setActiveSection] = useState("top");

  useEffect(() => {
    const ids = NAV_SECTIONS.map((s) => s.id);
    const elements = ids
      .map((id) => document.getElementById(id))
      .filter((el): el is HTMLElement => Boolean(el));
    if (elements.length === 0) return;

    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((entry) => entry.isIntersecting)
          .sort((a, b) => b.intersectionRatio - a.intersectionRatio);
        if (visible[0]?.target?.id) {
          setActiveSection(visible[0].target.id);
        }
      },
      { rootMargin: "-25% 0px -55% 0px", threshold: [0.05, 0.25, 0.5] }
    );

    elements.forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, []);

  return (
    <div id="top" className="min-h-screen bg-[var(--bg)] text-[var(--ink)]">
      {/* React Bits StaggeredMenu anchored on the LEFT with desktop sticky anchor nav */}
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
        headerExtra={
          <div className="flex items-center">
            <ThemeToggle />
          </div>
        }
        headerCenter={
          <nav
            aria-label="Landing sections"
            className="flex items-center gap-1 rounded-full border border-[var(--border)] bg-[var(--surface)]/92 px-2 py-1 shadow-sm"
          >
            {NAV_SECTIONS.map((sec) => {
              const isActive = activeSection === sec.id;
              return (
                <a
                  key={sec.id}
                  href={sec.href}
                  onClick={() => setActiveSection(sec.id)}
                  aria-current={isActive ? "page" : undefined}
                  className={`rounded-full px-2.5 py-1.5 text-[11px] font-semibold whitespace-nowrap transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-navy)] ${
                    isActive
                      ? "bg-[#1b3b6f] text-white shadow-sm"
                      : "text-[var(--ink)]/85 hover:bg-[var(--surface-muted)] hover:text-[var(--ink)]"
                  }`}
                >
                  {sec.label}
                </a>
              );
            })}
          </nav>
        }
        headerRightExtra={
          <Link
            href="/login"
            className="hidden md:inline-flex items-center gap-1.5 rounded-full border border-[var(--accent-green)]/40 bg-[var(--accent-green)] px-3.5 py-2 text-xs font-bold text-white shadow-sm hover:opacity-90 transition-opacity whitespace-nowrap"
          >
            Login / Register
          </Link>
        }
        onMenuOpen={() => {}}
        onMenuClose={() => {}}
      />

      {/* Warm Ivory & Terracotta Coral Editorial Hero with BG Image + Antigravity */}
      <div className="relative bg-[var(--bg)] text-[var(--ink)] overflow-hidden border-b border-[var(--border)]">
        {/* Healthcare Continuity Background Image */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 bg-cover bg-center opacity-55 dark:opacity-20 transition-opacity duration-300"
          style={{ backgroundImage: "url('/hero-bg.jpg')" }}
        />
        {/* Soft readable gradient veil */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 bg-gradient-to-r from-[var(--bg)]/88 via-[var(--bg)]/60 to-[var(--bg)]/35 dark:from-[var(--bg)]/92 dark:via-[var(--bg)]/78 dark:to-[var(--bg)]/55"
        />
        {/* React Bits Antigravity Interactive Hover Particle Ring */}
        <Antigravity count={88} magnetRadius={180} ringRadius={72} />

        {/* Soft warm editorial radial glows (coral, navy blue, sage green, soft yellow) */}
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
          className="pointer-events-none absolute -right-12 bottom-10 opacity-[0.10] flex flex-col gap-6 rotate-[-12deg] z-0"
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
                <ShinyText>Admin-Verified Continuity of Care Platform</ShinyText>
              </div>

              <div className="mt-5 mb-2">
                <DepthText
                  text="HealSync AI"
                  className="hs-font-heading"
                  layers={20}
                  depth={1.6}
                  faceColor="var(--ink)"
                  depthColor="#e05a47"
                  hoverPush={0.5}
                  fontSize="clamp(2.6rem, 5.6vw, 4.4rem)"
                  fontWeight={700}
                  tilt={6}
                />
              </div>

              <SplitText
                text="Healthcare that stays connected after the consultation."
                className="hs-font-heading mt-4 text-3xl sm:text-5xl lg:text-[3.4rem] font-semibold tracking-tight leading-[1.06] text-[var(--ink)]"
                delay={36}
              />

              <p className="hs-font-desc mt-6 max-w-2xl text-xl sm:text-2xl text-[var(--ink)] opacity-85">
                HealSync AI unifies patients, Admin-verified doctors, verified pharmacies, and lab technicians in
                one audited workspace—with consent-first pharmacy fulfilment, smart medication reminders,
                role-scoped emails, and neural voice follow-ups.
              </p>

              <div className="mt-9 flex flex-wrap items-center gap-6">
                <BrutalButton href="/register" label="Register as Patient" hoverLabel="Join HealSync" />
                <MorphButton href="/login" label="Sign In" />
              </div>

              <div className="mt-12 grid gap-6 sm:grid-cols-3 border-t border-[var(--border)] pt-8 max-w-2xl">
                <div>
                  <div className="text-2xl font-bold text-[var(--ink)]">6 Sub-Agents</div>
                  <div className="text-xs text-[var(--muted)] mt-1">Proposal-only coordination</div>
                </div>
                <div>
                  <div className="text-2xl font-bold text-[var(--ink)]">5 Role Portals</div>
                  <div className="text-xs text-[var(--muted)] mt-1">Server-side RBAC enforced</div>
                </div>
                <div className="flex items-center gap-3">
                  <NeonSwitch
                    checked={pulseActive}
                    onChange={setPulseActive}
                    label="Toggle Continuity Pulse Preview"
                  />
                  <div className="text-xs font-semibold text-[var(--muted)]">
                    Pulse {pulseActive ? "ON" : "OFF"}
                  </div>
                </div>
              </div>
            </div>

            {/* Rich Continuity Passport ReflectiveCard */}
            <div className="lg:col-span-5 flex flex-col items-center lg:items-end gap-4">
              <ReflectiveCard
                theme="dark"
                tint="#1b3b6f"
                metalness={0.82}
                roughness={0.28}
                shine={1.1}
                glare={0.5}
                width={340}
                height={430}
                radius={24}
              >
                <div className="flex h-full flex-col justify-between text-[#faf8f5]">
                  {/* Top Header */}
                  <div className="flex items-center justify-between text-xs">
                    <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 border border-white/15 px-2.5 py-1 font-semibold">
                      <ShieldCheck className="h-3.5 w-3.5 text-[#6fd1ad]" />
                      Verified Patient
                    </span>
                    <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[#d7e0ef]">
                      <span
                        className="h-2 w-2 rounded-full"
                        style={{ background: pulseActive ? "#2e8b67" : "#e6b43c" }}
                      />
                      {pulseActive ? "Pulse Active" : "Standby"}
                    </span>
                  </div>

                  {/* Identity */}
                  <div className="mt-4">
                    <h3 className="hs-font-heading text-3xl font-bold tracking-tight text-white">Aarav Sharma</h3>
                    <p className="hs-font-desc text-base text-[#d7e0ef] mt-0.5">
                      Continuity Passport • Mumbai • Treating: Dr. Meera Nair
                    </p>
                  </div>

                  {/* Rich Clinical Snapshot Rows */}
                  <div className="space-y-2.5 my-auto py-3">
                    <div className="rounded-xl bg-white/8 border border-white/12 p-3 flex items-center justify-between gap-3">
                      <div className="flex items-center gap-2.5">
                        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#e05a47]/25 text-[#f28574]">
                          <FileCheck2 className="h-4 w-4" />
                        </span>
                        <div>
                          <div className="hs-font-heading text-base font-bold leading-tight">Prescription RX-104</div>
                          <div className="hs-font-desc text-sm text-[#d7e0ef]">Metformin 500mg • Twice daily</div>
                        </div>
                      </div>
                      <span className="hs-font-label rounded-full bg-[#2e8b67]/30 text-[#86e3be] px-2.5 py-0.5 text-[9px]">
                        Approved
                      </span>
                    </div>

                    <div className="rounded-xl bg-white/8 border border-white/12 p-3 flex items-center justify-between gap-3">
                      <div className="flex items-center gap-2.5">
                        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#e6b43c]/25 text-[#f6cf6b]">
                          <Bell className="h-4 w-4" />
                        </span>
                        <div>
                          <div className="hs-font-heading text-base font-bold leading-tight">Next Reminder</div>
                          <div className="hs-font-desc text-sm text-[#d7e0ef]">Evening dose • 8:00 PM</div>
                        </div>
                      </div>
                      <span className="hs-font-label rounded-full bg-[#e6b43c]/25 text-[#f6cf6b] px-2.5 py-0.5 text-[9px]">
                        Due Soon
                      </span>
                    </div>

                    <div className="rounded-xl bg-white/8 border border-white/12 p-3 flex items-center justify-between gap-3">
                      <div className="flex items-center gap-2.5">
                        <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#2e8b67]/25 text-[#86e3be]">
                          <Pill className="h-4 w-4" />
                        </span>
                        <div>
                          <div className="hs-font-heading text-base font-bold leading-tight">CityCare Pharmacy</div>
                          <div className="hs-font-desc text-sm text-[#d7e0ef]">Admin-verified partner</div>
                        </div>
                      </div>
                      <span className="hs-font-label rounded-full bg-white/15 text-white px-2.5 py-0.5 text-[9px]">
                        Dispatched
                      </span>
                    </div>
                  </div>

                  {/* Footer */}
                  <div className="flex items-end justify-between border-t border-white/12 pt-3">
                    <div>
                      <div className="hs-font-label text-[9px] text-[#a9b8d4]">Passport ID</div>
                      <div className="font-mono text-sm font-semibold tracking-wider mt-0.5">HS-P001-2026</div>
                    </div>
                    <div className="hs-font-label inline-flex items-center gap-1.5 rounded-lg bg-[#2e8b67]/25 border border-[#2e8b67]/40 px-2.5 py-1 text-[10px] text-[#86e3be]">
                      <CalendarCheck className="h-3.5 w-3.5" />
                      94% Adherence
                    </div>
                  </div>
                </div>
              </ReflectiveCard>
            </div>
          </div>
        </section>
      </div>

      {/* React Bits TextLoop Crossed Ribbon Band */}
      <div className="relative bg-[var(--bg)] border-b border-[var(--border)] py-2 overflow-hidden">
        <TextLoop
          text="Admin Verified ✦ Consent First ✦ Smart Reminders ✦ Continuity of Care ✦ Multilingual Voice"
          shape="wave"
          speed={68}
          separator="✦"
          curviness={24}
          fontSize={24}
          fontWeight={700}
          letterSpacing={2.5}
          ribbon
          ribbonColor="#1b3b6f"
          ribbonWidth={52}
          cross
          crossColor="#e05a47"
          crossAngle={6}
          edgeFade={0.25}
          draggable
          pauseOnHover
          scrollBoost={0.35}
        />
      </div>

      {/* Dedicated "What is HealSync AI?" Section */}
      <WhatIsHealSyncSection />

      {/* Dedicated "About Us" Section */}
      <AboutUsSection />

      {/* Interactive End-to-End Workflow Showcase ("How It Works" & "Features") */}
      <section id="how-it-works" className="scroll-mt-24 mx-auto max-w-7xl px-6 py-24 bg-[var(--bg)]">
        <span id="workflow" className="scroll-mt-24" aria-hidden="true" />
        <FadeContent>
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-10">
            <div className="max-w-2xl">
              <div className="inline-flex items-center gap-2 rounded-full border border-[#1b3b6f]/25 bg-[#1b3b6f]/8 px-3 py-1 text-[10px] hs-font-label text-[#1b3b6f] dark:text-[#93c5fd] mb-4">
                How It Works • 8-Stage Architecture
              </div>
              <div className="mb-3">
                <DepthText
                  text="How It Works"
                  className="hs-font-heading"
                  layers={18}
                  depth={1.5}
                  faceColor="var(--ink)"
                  depthColor="#2e8b67"
                  hoverPush={0.45}
                  fontSize="clamp(2.4rem, 5vw, 4rem)"
                  fontWeight={700}
                  tilt={5.5}
                />
              </div>
              <h2 className="text-3xl sm:text-4xl font-semibold tracking-tight text-[var(--ink)]">
                Hover to explore the entire workflow
              </h2>
              <p className="hs-font-desc mt-3 text-xl text-[var(--ink)] opacity-80">
                Every stage connects Admin-verified onboarding, patient pharmacy consent, smart reminders, and full audit logging.
              </p>
            </div>
          </div>
        </FadeContent>

        <WorkflowShowcase />

        <HealSyncWorkflowRelay />

        <div id="features" className="scroll-mt-24 pt-14 mt-10 border-t border-[var(--border)]">
          <div className="mb-6">
            <p className="hs-font-label text-xs font-bold uppercase tracking-[0.14em] text-[var(--accent-green)]">
              Core Platform Features
            </p>
            <h3 className="hs-font-heading mt-1 text-2xl sm:text-3xl font-bold text-[var(--ink)]">
              Six Connected Capabilities Built Into HealSync AI
            </h3>
          </div>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {JOURNEY.map((item, idx) => (
              <FadeContent key={item.step} delay={idx * 0.04}>
                <SpotlightCard className="p-6 h-full bg-[var(--surface)] border border-[var(--border)] shadow-sm">
                  <div className="flex items-center justify-between">
                    <span className={`font-mono text-xs font-bold border rounded-md px-2 py-0.5 ${item.badgeCls}`}>
                      {item.step}
                    </span>
                    {item.icon}
                  </div>
                  <h4 className="mt-4 text-lg font-bold text-[var(--ink)]">{item.title}</h4>
                  <p className="mt-2 text-sm leading-relaxed text-[var(--muted)]">{item.desc}</p>
                </SpotlightCard>
              </FadeContent>
            ))}
          </div>
        </div>
      </section>

      {/* Role Portals */}
      <section id="portals" className="border-t border-[var(--border)] bg-[var(--surface-muted)]">
        <div className="mx-auto max-w-7xl px-6 py-24">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-6">
            <div className="max-w-2xl">
              <div className="mb-3">
                <DepthText
                  text="5 Portals"
                  className="hs-font-heading"
                  layers={18}
                  depth={1.5}
                  faceColor="var(--ink)"
                  depthColor="#e6b43c"
                  hoverPush={0.45}
                  fontSize="clamp(2.4rem, 5vw, 4rem)"
                  fontWeight={700}
                  tilt={5.5}
                />
              </div>
              <h2 className="text-3xl sm:text-4xl font-semibold tracking-tight text-[var(--ink)]">
                Dedicated workspaces for every care role
              </h2>
              <p className="hs-font-desc mt-3 text-xl text-[var(--ink)] opacity-80">
                Each account includes a one-click <span className="font-semibold not-italic hs-font-label text-xs text-[var(--ink)]">Run Demo</span> check, and Admin includes <span className="font-semibold not-italic hs-font-label text-xs text-[var(--ink)]">Run Agent Workflow</span>.
              </p>
            </div>
            <div className="scale-90 origin-right hidden lg:block">
              <DialLoader label="Multi-Agent Engine Ready" />
            </div>
          </div>

          <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
            {PORTALS.map((p) => (
              <FlipCard
                key={p.role}
                width="100%"
                height={244}
                radius={20}
                tiltMax={9}
                glareOpacity={0.18}
                background="var(--surface)"
                backBackground="#0f172a"
                color="var(--ink)"
                backColor="#faf8f5"
                shadowColor="#0f172a"
                shadowOpacity={0.14}
                ariaLabel={`${p.role} portal card — click or drag to flip`}
                front={
                  <div className="flex h-full flex-col justify-between p-5">
                    <div>
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#1b3b6f] text-[#faf8f5]">
                          {p.icon}
                        </div>
                        <span
                          className="h-2.5 w-2.5 rounded-full"
                          style={{ background: p.accent }}
                          aria-hidden="true"
                        />
                      </div>
                      <h3 className="mt-4 text-lg font-bold text-[var(--ink)]">{p.role}</h3>
                      <p className="mt-1.5 text-xs leading-relaxed text-[var(--muted)]">{p.desc}</p>
                    </div>
                    <div className="flex items-center justify-between pt-2 border-t border-[var(--border)]/70">
                      <span className="text-[11px] font-medium text-[var(--muted)]">Flip to explore</span>
                      <Link
                        href={p.href}
                        className="inline-flex items-center gap-1 text-xs font-bold text-[#e05a47] hover:underline"
                      >
                        Open <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                    </div>
                  </div>
                }
                back={
                  <div className="flex h-full flex-col justify-between p-5 text-[#faf8f5]">
                    <div>
                      <div className="flex items-center justify-between gap-2 mb-3">
                        <span className="hs-font-label text-[10px] text-[#f28574]">{p.role}</span>
                        <span
                          className="flex h-7 w-7 items-center justify-center rounded-lg text-white"
                          style={{ background: p.accent }}
                        >
                          {p.icon}
                        </span>
                      </div>
                      <ul className="space-y-2 text-xs text-[#d7e0ef]">
                        {p.highlights.map((item) => (
                          <li key={item} className="flex items-start gap-2">
                            <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-[#6fd1ad] mt-0.5" />
                            <span>{item}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                    <Link
                      href={p.href}
                      className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-[#e05a47] px-3 py-2 text-xs font-bold text-white shadow-sm hover:opacity-90 transition-opacity"
                    >
                      Open portal <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </div>
                }
              />
            ))}
          </div>
        </div>
      </section>

      {/* Real Database-Backed Feedback + Admin-Approved Testimonials */}
      <FeedbackSection />

      {/* Interactive Category-Filtered & Searchable FAQ Section */}
      <FAQSection />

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
              From Admin-verified onboarding and consent-first pharmacy fulfilment to smart reminders and full audit trails—explore every portal live.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-5">
            <BrutalButton href="/login" label="Open Portal" hoverLabel="Let's Go" />
          </div>
        </div>
      </section>

      {/* Footer with Full Navigation */}
      <footer className="bg-[#0f172a] text-[#c7d2e5] border-t border-[#1e293b]">
        <div className="mx-auto flex max-w-7xl flex-col gap-5 px-6 py-10 text-xs">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-[#1e293b] pb-6">
            <div className="flex items-center gap-2 text-[#faf8f5] font-semibold">
              <CheckCircle2 className="h-4 w-4 text-[#2e8b67]" />
              HealSync AI — End-to-End Continuity of Care Platform
            </div>
            <nav aria-label="Footer navigation" className="flex flex-wrap items-center gap-x-5 gap-y-2">
              {NAV_SECTIONS.map((sec) => (
                <a
                  key={sec.id}
                  href={sec.href}
                  className="text-[#cbd5e1] hover:text-white transition-colors font-medium"
                >
                  {sec.label}
                </a>
              ))}
              <Link href="/login" className="text-[#86e3be] hover:text-white font-semibold transition-colors">
                Login / Register
              </Link>
            </nav>
          </div>
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 text-[#94a3b8]">
            <span>AI assists workflow coordination only and never replaces qualified clinicians.</span>
            <span>Demo mode uses fictional clinical records for continuity-of-care demonstration.</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
