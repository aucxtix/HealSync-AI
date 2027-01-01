"use client";

import React, { useMemo, useState } from "react";
import { ChevronDown, HelpCircle, Search, X } from "lucide-react";
import { FadeContent, SplitText } from "@/components/ReactBits";

type FAQCategory =
  | "All"
  | "General"
  | "Patients"
  | "Pharmacy"
  | "Diagnostics"
  | "Reminders"
  | "Privacy and Security";

interface FAQItem {
  id: string;
  category: Exclude<FAQCategory, "All">;
  question: string;
  answer: string;
  availability: "Implemented" | "Implemented · Configurable";
}

const CATEGORIES: FAQCategory[] = [
  "All",
  "General",
  "Patients",
  "Pharmacy",
  "Diagnostics",
  "Reminders",
  "Privacy and Security",
];

const FAQ_ITEMS: FAQItem[] = [
  // General (4)
  {
    id: "gen-1",
    category: "General",
    question: "What is HealSync AI?",
    answer:
      "HealSync AI is an AI-assisted healthcare coordination platform designed to connect patients, doctors, verified pharmacies and diagnostic services through an integrated digital healthcare journey. AI supports task routing, workflow healing, and reminders while qualified clinicians keep all medical authority.",
    availability: "Implemented",
  },
  {
    id: "gen-2",
    category: "General",
    question: "What problem does it solve?",
    answer:
      "Outpatient care often fragments right after an appointment: prescriptions, lab follow-ups, pharmacy fulfilment, and daily medicine schedules sit in separate silos. HealSync AI brings doctor consultations, consent-gated pharmacy fulfilment, diagnostics, and smart reminders into one auditable workflow.",
    availability: "Implemented",
  },
  {
    id: "gen-3",
    category: "General",
    question: "Who can use HealSync AI?",
    answer:
      "HealSync AI provides dedicated role-based portals for Patients, Doctors, Pharmacists, Lab Technicians, and Platform Administrators. New patients can self-register, while Doctors and Pharmacies require Admin verification before receiving active clinical or fulfilment access.",
    availability: "Implemented",
  },
  {
    id: "gen-4",
    category: "General",
    question: "How does HealSync AI work?",
    answer:
      "After registering and updating a medical profile, a patient books an available doctor slot. The doctor conducts the consultation and confirms a digital prescription. The patient receives an Approve/Deny prompt before any pharmacy sees the prescription, tracks optional home lab collections, and logs medicine reminders over time.",
    availability: "Implemented",
  },

  // Patients (4)
  {
    id: "pat-1",
    category: "Patients",
    question: "How can I register?",
    answer:
      "Click 'Register as Patient' on the landing page or open the Register tab on /register to create a patient account using your name, email address, and password. Patient accounts sign in immediately through role-based JWT authentication.",
    availability: "Implemented",
  },
  {
    id: "pat-2",
    category: "Patients",
    question: "How can I consult a doctor?",
    answer:
      "Inside the Patient Portal under 'Doctors & Booking', browse Admin-verified doctors, inspect open consultation slots, and book a confirmed appointment. Your treating doctor reviews your uploaded medical profile and consultation task in the Doctor Portal.",
    availability: "Implemented",
  },
  {
    id: "pat-3",
    category: "Patients",
    question: "Can I access my medical reports?",
    answer:
      "Yes. In the Patient Portal under 'Medical Reports', you can upload PDF medical or blood reports and view diagnostic reports submitted by lab technicians for your account, alongside status history.",
    availability: "Implemented",
  },
  {
    id: "pat-4",
    category: "Patients",
    question: "How can I view my prescription?",
    answer:
      "All prescriptions digitally created and confirmed by your doctor appear in your Patient Portal under 'Rx & Orders' and trigger an email notification when configured. Even if you decline pharmacy delivery, your verified prescription stays accessible in your account.",
    availability: "Implemented",
  },

  // Pharmacy (4)
  {
    id: "pharm-1",
    category: "Pharmacy",
    question: "Is using HealSync pharmacy service compulsory?",
    answer:
      "No. Using HealSync's verified pharmacy network is completely optional. Every confirmed prescription requires your explicit approval before any pharmacy is notified or invited to fulfil it.",
    availability: "Implemented",
  },
  {
    id: "pharm-2",
    category: "Pharmacy",
    question: "How does patient approval work?",
    answer:
      "When a doctor digitally confirms a prescription, HealSync AI records a pending consent gate and notifies you in-app and via a secure, time-limited email link. Selecting APPROVE matches nearby Admin-verified pharmacies with available stock; order status then progresses through Pending, Accepted, Processing, Dispatched, and Delivered.",
    availability: "Implemented",
  },
  {
    id: "pharm-3",
    category: "Pharmacy",
    question: "What happens when I deny pharmacy service?",
    answer:
      "If you select DENY, the pharmacy service request is marked as declined and your prescription is never forwarded to any pharmacy. You keep full access to your doctor's digital prescription inside your patient account to purchase medicines independently.",
    availability: "Implemented",
  },
  {
    id: "pharm-4",
    category: "Pharmacy",
    question: "Are pharmacies verified by Admin?",
    answer:
      "Yes. Pharmacies cannot receive prescription requests until an Administrator completes credential checks, physical verification, and an in-person interview record inside the Admin Onboarding & Verification workspace.",
    availability: "Implemented",
  },

  // Diagnostics (2)
  {
    id: "diag-1",
    category: "Diagnostics",
    question: "How are diagnostic tests coordinated?",
    answer:
      "Doctors can order diagnostic tests inside the clinical workflow. Lab technicians view assigned test requests, coordinate home sample collection or lab appointments, update collection status, and submit verified diagnostic reports linked to the patient's record.",
    availability: "Implemented",
  },
  {
    id: "diag-2",
    category: "Diagnostics",
    question: "How can I access my reports?",
    answer:
      "Once a lab technician submits a completed diagnostic report (or when you upload an external report), the document becomes available inside the 'Medical Reports' tab of the Patient Portal and in the assigned Doctor Portal.",
    availability: "Implemented",
  },

  // Reminders (2)
  {
    id: "rem-1",
    category: "Reminders",
    question: "How do medicine reminders work?",
    answer:
      "HealSync AI schedules prescription dose, consultation, refill, lab appointment, and follow-up reminders with deduplication rules to avoid duplicate alerts. Reminders appear in your in-app Notification Center and can also dispatch email alerts and optional Sarvam AI voice audio when configured on the server.",
    availability: "Implemented · Configurable",
  },
  {
    id: "rem-2",
    category: "Reminders",
    question: "Can I mark a medicine as taken or missed?",
    answer:
      "Yes. Every medication reminder supports quick actions: Taken, Not Taken, Remind Me Later, and Need Help. Each response is timestamped in the adherence log, and missed doses or help requests can notify your treating doctor.",
    availability: "Implemented",
  },

  // Privacy and Security (2)
  {
    id: "sec-1",
    category: "Privacy and Security",
    question: "Who can access my medical information?",
    answer:
      "Strict server-side Role-Based Access Control (RBAC) limits patient records to the patient themselves, their assigned treating doctor, authorized lab technicians working on an active test, and Admins for governance. Pharmacies never see prescriptions without explicit patient approval.",
    availability: "Implemented",
  },
  {
    id: "sec-2",
    category: "Privacy and Security",
    question: "How does HealSync AI protect patient information?",
    answer:
      "HealSync AI enforces bcrypt password hashing, JWT authentication, object-level authorization checks, duplicate-submission locks, centralized role-based email permission matrices (keeping SMTP credentials server-side only), time-limited approval tokens, and immutable audit logging across key actions.",
    availability: "Implemented",
  },
];

export default function FAQSection() {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState<FAQCategory>("All");
  const [openIds, setOpenIds] = useState<Record<string, boolean>>({ "gen-1": true });

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return FAQ_ITEMS.filter((item) => {
      const catMatch = category === "All" || item.category === category;
      if (!catMatch) return false;
      if (!q) return true;
      return (
        item.question.toLowerCase().includes(q) ||
        item.answer.toLowerCase().includes(q) ||
        item.category.toLowerCase().includes(q)
      );
    });
  }, [search, category]);

  const toggleItem = (id: string) => {
    setOpenIds((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <section
      id="faqs"
      className="scroll-mt-24 border-t border-[var(--border)] bg-[var(--surface-muted)]/55 py-24"
    >
      <div className="mx-auto max-w-5xl px-6">
        <FadeContent>
          <div className="text-center max-w-2xl mx-auto">
            <div className="hs-font-label inline-flex items-center gap-2 rounded-full border border-[var(--accent-navy)]/30 bg-[var(--accent-navy)]/8 px-3.5 py-1.5 text-xs font-bold uppercase tracking-[0.14em] text-[var(--accent-navy)]">
              <HelpCircle className="w-3.5 h-3.5" /> Answers Grounded in Live Functionality
            </div>
            <SplitText
              as="h2"
              text="Frequently Asked Questions"
              className="hs-font-heading mt-4 text-4xl sm:text-5xl font-bold tracking-tight text-[var(--ink)]"
            />
            <p className="mt-3 text-sm sm:text-base text-[var(--muted)]">
              Search or filter by category to learn how consultations, optional pharmacy consent, labs,
              reminders, and security work in HealSync AI.
            </p>
          </div>

          {/* Search + Category Controls */}
          <div className="mt-10 space-y-4">
            <div className="relative">
              <Search
                className="w-4 h-4 text-[var(--muted)] absolute left-4 top-1/2 -translate-y-1/2 pointer-events-none"
                aria-hidden="true"
              />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search FAQs (e.g., pharmacy consent, prescriptions, reminders, privacy)..."
                aria-label="Search frequently asked questions"
                style={{ paddingLeft: "2.75rem", paddingRight: "2.5rem" }}
                className="hs-input py-3 text-sm rounded-2xl"
              />
              {search && (
                <button
                  type="button"
                  onClick={() => setSearch("")}
                  aria-label="Clear FAQ search"
                  className="absolute right-3 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-[var(--muted)] hover:text-[var(--ink)] hover:bg-[var(--surface-muted)] cursor-pointer"
                >
                  <X className="w-4 h-4" />
                </button>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Filter FAQs by category">
              {CATEGORIES.map((cat) => {
                const count =
                  cat === "All" ? FAQ_ITEMS.length : FAQ_ITEMS.filter((i) => i.category === cat).length;
                const active = category === cat;
                return (
                  <button
                    key={cat}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setCategory(cat)}
                    className={`rounded-full border px-3.5 py-1.5 text-xs font-bold transition-all cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-navy)] ${
                      active
                        ? "border-[var(--accent-navy)] bg-[var(--accent-navy)] text-white shadow-sm"
                        : "border-[var(--border)] bg-[var(--surface)] text-[var(--ink)] hover:border-[var(--accent-green)]/60"
                    }`}
                  >
                    {cat} <span className="opacity-70 ml-1">({count})</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Accordion Results */}
          {filtered.length === 0 ? (
            <div className="mt-8 rounded-2xl border border-dashed border-[var(--border)] bg-[var(--surface)] p-8 text-center">
              <p className="text-base font-bold text-[var(--ink)]">No matching questions found</p>
              <p className="mt-1 text-sm text-[var(--muted)]">
                Try another keyword or clear your active filters to view all {FAQ_ITEMS.length} FAQs.
              </p>
              <button
                type="button"
                onClick={() => {
                  setSearch("");
                  setCategory("All");
                }}
                className="hs-btn-secondary mt-4 cursor-pointer"
              >
                Reset Search &amp; Filters
              </button>
            </div>
          ) : (
            <div className="mt-8 space-y-3">
              {filtered.map((item) => {
                const isOpen = !!openIds[item.id];
                const panelId = `faq-panel-${item.id}`;
                const btnId = `faq-btn-${item.id}`;
                return (
                  <div
                    key={item.id}
                    className={`rounded-2xl border transition-colors bg-[var(--surface)] ${
                      isOpen
                        ? "border-[var(--accent-green)]/60 shadow-sm"
                        : "border-[var(--border)] hover:border-[var(--accent-navy)]/40"
                    }`}
                  >
                    <button
                      id={btnId}
                      type="button"
                      aria-expanded={isOpen}
                      aria-controls={panelId}
                      onClick={() => toggleItem(item.id)}
                      className="w-full px-5 py-4 text-left flex items-center justify-between gap-4 rounded-2xl cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-navy)]"
                    >
                      <div className="flex flex-col sm:flex-row sm:items-center gap-1.5 sm:gap-3 min-w-0">
                        <span className="inline-flex w-fit rounded-full bg-[var(--surface-muted)] border border-[var(--border)] px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-[var(--accent-green)] shrink-0">
                          {item.category}
                        </span>
                        <span className="text-sm sm:text-base font-bold text-[var(--ink)] leading-snug">
                          {item.question}
                        </span>
                      </div>
                      <ChevronDown
                        className={`w-4 h-4 shrink-0 text-[var(--muted)] transition-transform duration-200 ${
                          isOpen ? "rotate-180 text-[var(--accent-green)]" : ""
                        }`}
                        aria-hidden="true"
                      />
                    </button>

                    <div
                      id={panelId}
                      role="region"
                      aria-labelledby={btnId}
                      className={`grid transition-[grid-template-rows,opacity] duration-200 ease-out ${
                        isOpen ? "grid-rows-[1fr] opacity-100" : "grid-rows-[0fr] opacity-0"
                      }`}
                    >
                      <div className="overflow-hidden">
                        <div className="px-5 pb-5 pt-1 border-t border-[var(--border)]/60">
                          <p className="text-sm leading-relaxed text-[var(--muted)]">{item.answer}</p>
                          <p className="mt-2.5 text-[11px] font-semibold text-[var(--accent-navy)]">
                            Feature Status: {item.availability}
                          </p>
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </FadeContent>
      </div>
    </section>
  );
}
