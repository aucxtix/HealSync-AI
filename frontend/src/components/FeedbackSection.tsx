"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Loader2,
  MessageSquareHeart,
  Send,
  ShieldCheck,
  Star,
} from "lucide-react";
import { API_BASE } from "@/lib/api";
import { FadeContent, SplitText } from "@/components/ReactBits";
import GlideSelect from "@/components/GlideSelect";

interface ApprovedFeedback {
  feedback_id: string;
  name: string;
  user_role: string;
  rating: number;
  category: string;
  message: string;
  created_at: string;
}

const ROLE_OPTIONS = [
  { value: "Patient", label: "Patient", tag: "Care recipient" },
  { value: "Doctor", label: "Doctor", tag: "Clinician" },
  { value: "Pharmacist", label: "Pharmacist", tag: "Pharmacy partner" },
  { value: "Lab Technician", label: "Lab Technician", tag: "Diagnostics" },
  { value: "Caregiver / Family", label: "Caregiver / Family", tag: "Supporter" },
  { value: "Healthcare Administrator", label: "Healthcare Administrator", tag: "Operations" },
  { value: "Visitor / Evaluator", label: "Visitor / Evaluator", tag: "Reviewer" },
];

const CATEGORY_OPTIONS = [
  { value: "Overall Experience", label: "Overall Experience" },
  { value: "User Interface", label: "User Interface" },
  { value: "Doctor Consultation", label: "Doctor Consultation" },
  { value: "Pharmacy Services", label: "Pharmacy Services" },
  { value: "Diagnostic Services", label: "Diagnostic Services" },
  { value: "Reminders", label: "Reminders" },
  { value: "Technical Issue", label: "Technical Issue" },
  { value: "Suggestion", label: "Suggestion" },
  { value: "Other", label: "Other" },
];

export default function FeedbackSection() {
  const [name, setName] = useState("");
  const [userRole, setUserRole] = useState("Patient");
  const [rating, setRating] = useState(5);
  const [hoverRating, setHoverRating] = useState(0);
  const [category, setCategory] = useState("Overall Experience");
  const [message, setMessage] = useState("");
  const [contactEmail, setContactEmail] = useState("");
  const [publicConsent, setPublicConsent] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  const [approvedItems, setApprovedItems] = useState<ApprovedFeedback[]>([]);
  const [loadingApproved, setLoadingApproved] = useState(true);

  const loadApprovedFeedback = useCallback(async () => {
    setLoadingApproved(true);
    try {
      const res = await fetch(`${API_BASE}/api/feedback/approved?limit=9`, { cache: "no-store" });
      if (res.ok) {
        const data = await res.json();
        setApprovedItems(Array.isArray(data?.items) ? data.items : []);
      }
    } catch {
      // Non-fatal: keep UI responsive if backend is temporarily unreachable
    } finally {
      setLoadingApproved(false);
    }
  }, []);

  useEffect(() => {
    void loadApprovedFeedback();
  }, [loadApprovedFeedback]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;
    setErrorMsg("");
    setSuccessMsg("");

    const trimmedMsg = message.trim();
    const trimmedEmail = contactEmail.trim();
    if (trimmedMsg.length < 10) {
      setErrorMsg("Please write at least 10 characters describing your feedback or experience.");
      return;
    }
    if (trimmedEmail && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(trimmedEmail)) {
      setErrorMsg("Please enter a valid contact email address or leave it empty.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await fetch(`${API_BASE}/api/feedback`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: name.trim(),
          user_role: userRole,
          rating,
          category,
          message: trimmedMsg,
          contact_email: trimmedEmail,
          public_consent: publicConsent,
        }),
      });
      const payload = await res.json().catch(() => ({}));
      if (!res.ok) {
        // Preserve all form fields so user never loses typed input on failure
        const detail =
          typeof payload?.detail === "string"
            ? payload.detail
            : Array.isArray(payload?.detail)
              ? payload.detail[0]?.msg || "Please check your feedback entries."
              : `Unable to submit feedback (${res.status}).`;
        setErrorMsg(detail);
        return;
      }

      setSuccessMsg(
        payload?.message ||
          "Thank you! Your feedback has been saved and queued for review."
      );
      setName("");
      setMessage("");
      setContactEmail("");
      setPublicConsent(false);
      setRating(5);
    } catch {
      // Preserve form state on network failure
      setErrorMsg("Network error while saving feedback. Your text has been preserved — please retry.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section id="feedback" className="scroll-mt-24 py-24 bg-[var(--bg)]">
      <div className="mx-auto max-w-7xl px-6">
        <FadeContent>
          <div className="grid gap-10 lg:grid-cols-12 lg:items-start">
            {/* Left: Real Database-Backed Feedback Form */}
            <div className="lg:col-span-6 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 sm:p-8 shadow-sm">
              <div className="hs-font-label inline-flex items-center gap-2 rounded-full border border-[var(--accent-green)]/35 bg-[var(--accent-green)]/10 px-3.5 py-1 text-[11px] font-bold uppercase tracking-[0.14em] text-[var(--accent-green)]">
                <MessageSquareHeart className="w-3.5 h-3.5" /> Moderated Community Feedback
              </div>
              <SplitText
                as="h2"
                text="We Value Your Feedback"
                className="hs-font-heading mt-3 text-3xl sm:text-4xl font-bold tracking-tight text-[var(--ink)]"
              />
              <p className="mt-2 text-sm sm:text-base text-[var(--muted)]">
                Help us improve the HealSync AI experience.
              </p>

              <form onSubmit={handleSubmit} noValidate className="mt-6 space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label htmlFor="fb-name" className="hs-font-label block text-[11px] font-bold uppercase tracking-wider text-[var(--muted)] mb-1.5">
                      Name <span className="font-normal lowercase">(optional)</span>
                    </label>
                    <input
                      id="fb-name"
                      type="text"
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      maxLength={100}
                      placeholder="Your name or leave blank"
                      className="hs-input"
                    />
                  </div>

                  <div>
                    <label className="hs-font-label block text-[11px] font-bold uppercase tracking-wider text-[var(--muted)] mb-1.5">
                      Your Role <span className="text-[var(--accent-coral)]">*</span>
                    </label>
                    <GlideSelect
                      options={ROLE_OPTIONS}
                      value={userRole}
                      onChange={(val) => setUserRole(val)}
                      ariaLabel="Select user role"
                      showTags
                      menuWidth={240}
                      className="w-full"
                    />
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2 sm:items-end">
                  <div>
                    <span className="hs-font-label block text-[11px] font-bold uppercase tracking-wider text-[var(--muted)] mb-1.5">
                      Overall Rating <span className="text-[var(--accent-coral)]">*</span>
                    </span>
                    <div
                      className="flex items-center gap-1.5 rounded-xl border border-[var(--border)] bg-[var(--surface-muted)] px-3 py-2 w-fit"
                      role="radiogroup"
                      aria-label="Overall rating out of 5 stars"
                    >
                      {[1, 2, 3, 4, 5].map((star) => {
                        const filled = (hoverRating || rating) >= star;
                        return (
                          <button
                            key={star}
                            type="button"
                            role="radio"
                            aria-checked={rating === star}
                            aria-label={`${star} star${star > 1 ? "s" : ""}`}
                            onMouseEnter={() => setHoverRating(star)}
                            onMouseLeave={() => setHoverRating(0)}
                            onClick={() => setRating(star)}
                            className="p-1 rounded-lg transition-transform hover:scale-110 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-navy)]"
                          >
                            <Star
                              className={`w-5 h-5 transition-colors ${
                                filled
                                  ? "fill-[var(--accent-yellow)] text-[var(--accent-yellow)]"
                                  : "text-[var(--muted)]"
                              }`}
                            />
                          </button>
                        );
                      })}
                      <span className="ml-2 text-xs font-bold text-[var(--ink)]">{rating}/5</span>
                    </div>
                  </div>

                  <div>
                    <label className="hs-font-label block text-[11px] font-bold uppercase tracking-wider text-[var(--muted)] mb-1.5">
                      Feedback Category <span className="text-[var(--accent-coral)]">*</span>
                    </label>
                    <GlideSelect
                      options={CATEGORY_OPTIONS}
                      value={category}
                      onChange={(val) => setCategory(val)}
                      ariaLabel="Select feedback category"
                      showTags={false}
                      menuWidth={240}
                      className="w-full"
                    />
                  </div>
                </div>

                <div>
                  <div className="flex items-center justify-between mb-1.5">
                    <label htmlFor="fb-message" className="hs-font-label text-[11px] font-bold uppercase tracking-wider text-[var(--muted)]">
                      Written Feedback <span className="text-[var(--accent-coral)]">*</span>
                    </label>
                    <span className="text-[11px] text-[var(--muted)]">{message.trim().length}/2000</span>
                  </div>
                  <textarea
                    id="fb-message"
                    rows={4}
                    required
                    minLength={10}
                    maxLength={2000}
                    value={message}
                    onChange={(e) => setMessage(e.target.value)}
                    placeholder="Share what worked well, usability suggestions, or issues you encountered (minimum 10 characters)..."
                    className="hs-input resize-y"
                  />
                </div>

                <div>
                  <label htmlFor="fb-email" className="hs-font-label block text-[11px] font-bold uppercase tracking-wider text-[var(--muted)] mb-1.5">
                    Contact Email <span className="font-normal lowercase">(optional — never displayed publicly)</span>
                  </label>
                  <input
                    id="fb-email"
                    type="email"
                    value={contactEmail}
                    onChange={(e) => setContactEmail(e.target.value)}
                    maxLength={160}
                    placeholder="you@example.com"
                    className="hs-input"
                  />
                </div>

                <label className="flex items-start gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface-muted)]/70 p-3.5 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={publicConsent}
                    onChange={(e) => setPublicConsent(e.target.checked)}
                    className="mt-0.5 h-4 w-4 rounded accent-[var(--accent-green)] cursor-pointer"
                  />
                  <span className="text-xs leading-relaxed text-[var(--muted)]">
                    I give permission to display my first name/role and written feedback on the HealSync AI
                    website after Admin review and approval. (Contact email is always kept private.)
                  </span>
                </label>

                {errorMsg && (
                  <div
                    role="alert"
                    className="rounded-xl border border-[var(--accent-coral)]/45 bg-[var(--accent-coral)]/10 px-4 py-3 text-xs font-medium text-[var(--ink)] flex items-start gap-2.5"
                  >
                    <AlertCircle className="w-4 h-4 text-[var(--accent-coral)] shrink-0 mt-0.5" />
                    <span>{errorMsg}</span>
                  </div>
                )}

                {successMsg && (
                  <div
                    role="status"
                    className="rounded-xl border border-[var(--accent-green)]/45 bg-[var(--accent-green)]/12 px-4 py-3 text-xs font-medium text-[var(--ink)] flex items-start gap-2.5"
                  >
                    <CheckCircle2 className="w-4 h-4 text-[var(--accent-green)] shrink-0 mt-0.5" />
                    <span>{successMsg}</span>
                  </div>
                )}

                <button
                  type="submit"
                  disabled={submitting}
                  className="hs-btn-primary w-full justify-center py-3 text-sm disabled:opacity-65 cursor-pointer"
                >
                  {submitting ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" /> Saving Feedback...
                    </>
                  ) : (
                    <>
                      <Send className="w-4 h-4" /> Submit Feedback
                    </>
                  )}
                </button>
              </form>
            </div>

            {/* Right: Admin-Approved Public Testimonials Feed */}
            <div className="lg:col-span-6 space-y-5">
              <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 sm:p-8">
                <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-[var(--border)]">
                  <div>
                    <p className="hs-font-label text-[11px] font-bold uppercase tracking-[0.14em] text-[var(--accent-navy)]">
                      Verified Public Voices
                    </p>
                    <h3 className="hs-font-heading mt-0.5 text-2xl sm:text-3xl font-bold text-[var(--ink)]">
                      Admin-Approved Feedback
                    </h3>
                  </div>
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--accent-green)]/35 bg-[var(--accent-green)]/10 px-3 py-1 text-[11px] font-bold text-[var(--accent-green)]">
                    <ShieldCheck className="w-3.5 h-3.5" /> Moderated &amp; Consented
                  </span>
                </div>

                {loadingApproved ? (
                  <div className="mt-6 space-y-3" aria-busy="true">
                    {[1, 2].map((i) => (
                      <div key={i} className="h-24 rounded-2xl bg-[var(--surface-muted)] animate-pulse" />
                    ))}
                  </div>
                ) : approvedItems.length === 0 ? (
                  <div className="mt-6 rounded-2xl border border-dashed border-[var(--border)] bg-[var(--surface-muted)]/60 p-7 text-center">
                    <p className="text-sm font-bold text-[var(--ink)]">No published feedback yet</p>
                    <p className="mt-1.5 text-xs leading-relaxed text-[var(--muted)] max-w-md mx-auto">
                      Only real submissions where the author opted into public display AND an Administrator
                      approved them appear here. Submit feedback on the left to test the live moderation workflow.
                    </p>
                  </div>
                ) : (
                  <div className="mt-6 space-y-4">
                    {approvedItems.map((item) => (
                      <article
                        key={item.feedback_id}
                        className="rounded-2xl border border-[var(--border)] bg-[var(--surface-muted)]/65 p-5 transition-colors hover:border-[var(--accent-green)]/45"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-bold text-[var(--ink)]">{item.name}</span>
                            <span className="rounded-full border border-[var(--border)] bg-[var(--surface)] px-2.5 py-0.5 text-[10px] font-bold text-[var(--accent-navy)]">
                              {item.user_role}
                            </span>
                          </div>
                          <div className="flex items-center gap-0.5" aria-label={`${item.rating} out of 5 stars`}>
                            {Array.from({ length: 5 }).map((_, idx) => (
                              <Star
                                key={idx}
                                className={`w-3.5 h-3.5 ${
                                  idx < item.rating
                                    ? "fill-[var(--accent-yellow)] text-[var(--accent-yellow)]"
                                    : "text-[var(--border)]"
                                }`}
                              />
                            ))}
                          </div>
                        </div>
                        <p className="mt-2.5 text-sm leading-relaxed text-[var(--ink)]/90">
                          &ldquo;{item.message}&rdquo;
                        </p>
                        <div className="mt-3 flex items-center justify-between text-[11px] text-[var(--muted)]">
                          <span>Category: {item.category}</span>
                          <span>{item.created_at.slice(0, 10)}</span>
                        </div>
                      </article>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        </FadeContent>
      </div>
    </section>
  );
}
