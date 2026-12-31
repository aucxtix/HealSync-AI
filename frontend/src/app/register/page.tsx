"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Activity, ArrowRight } from "lucide-react";
import { AuthUser, apiFetch, setSession } from "@/lib/api";

export default function RegisterPage() {
  const router = useRouter();
  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    location: "Mumbai",
    language: "English",
    phone: "",
    emergency_contact_name: "",
    emergency_contact_email: "",
  });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const data = await apiFetch<{ access_token: string; user: AuthUser }>("/api/auth/register", {
        method: "POST",
        body: JSON.stringify(form),
      });
      setSession(data.access_token, data.user);
      router.push("/patient");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#f8fafc] flex flex-col justify-center items-center p-6">
      <div className="w-full max-w-lg">
        <Link href="/" className="flex items-center justify-center gap-2.5 mb-8">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#0f172a] text-white">
            <Activity className="h-5 w-5" />
          </span>
          <span className="text-xl font-semibold tracking-tight text-[#0f172a]">HealSync AI</span>
        </Link>

        <div className="hs-card p-8">
          <h1 className="font-bold tracking-tight text-3xl text-[#0f172a]">Patient registration</h1>
          <p className="mt-1.5 text-sm text-[#475569]">
            Create your account to book consultations, track prescriptions, and manage recovery.
          </p>

          <form onSubmit={handleSubmit} className="mt-6 grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-[#334155] mb-1">Full name</label>
              <input className="hs-input" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-[#334155] mb-1">Email</label>
              <input type="email" className="hs-input" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
            </div>
            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-[#334155] mb-1">Password (min 8 characters)</label>
              <input type="password" minLength={8} className="hs-input" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#334155] mb-1">City / Location</label>
              <input className="hs-input" value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#334155] mb-1">Preferred language</label>
              <select className="hs-input" value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value })}>
                <option value="English">English</option>
                <option value="Hindi">Hindi</option>
                <option value="Marathi">Marathi</option>
                <option value="Kannada">Kannada</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#334155] mb-1">Emergency contact name</label>
              <input className="hs-input" value={form.emergency_contact_name} onChange={(e) => setForm({ ...form, emergency_contact_name: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold text-[#334155] mb-1">Emergency contact email</label>
              <input type="email" className="hs-input" value={form.emergency_contact_email} onChange={(e) => setForm({ ...form, emergency_contact_email: e.target.value })} />
            </div>

            {error && (
              <div className="sm:col-span-2 rounded-lg border border-[#fecaca] bg-[#fef2f2] px-3 py-2 text-xs text-[#991b1b]">
                {error}
              </div>
            )}

            <button type="submit" disabled={loading} className="sm:col-span-2 hs-btn-primary py-2.5">
              {loading ? "Creating account..." : "Create account"}
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          <p className="mt-6 text-center text-xs text-[#475569]">
            Already registered?{" "}
            <Link href="/login" className="font-semibold text-[#0f766e] hover:underline">
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
