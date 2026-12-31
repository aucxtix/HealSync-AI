"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Activity, ArrowRight, ShieldCheck } from "lucide-react";
import { AuthUser, apiFetch, roleHome, setSession } from "@/lib/api";

const DEMO_USERS = [
  { label: "Patient (P001)", email: "furatixxx@gmail.com", pass: "Patient@123" },
  { label: "Doctor (D001)", email: "mediconnect.doctor7@gmail.com", pass: "Doctor@123" },
  { label: "Pharmacist", email: "mediconnect.pharma07@gmail.com", pass: "Pharma@123" },
  { label: "Lab Tech", email: "mediconnect.labtech@gmail.com", pass: "LabTech@123" },
  { label: "Admin", email: "mediconnect.system.agent@gmail.com", pass: "Admin@123" },
];

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("furatixxx@gmail.com");
  const [password, setPassword] = useState("Patient@123");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const data = await apiFetch<{ access_token: string; user: AuthUser }>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      setSession(data.access_token, data.user);
      router.push(roleHome(data.user.role));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#f8fafc] flex flex-col justify-center items-center p-6">
      <div className="w-full max-w-md">
        <Link href="/" className="flex items-center justify-center gap-2.5 mb-8">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#0f172a] text-white">
            <Activity className="h-5 w-5" />
          </span>
          <span className="text-xl font-semibold tracking-tight text-[#0f172a]">HealSync AI</span>
        </Link>

        <div className="hs-card p-8">
          <h1 className="font-bold tracking-tight text-3xl text-[#0f172a]">Sign in to your portal</h1>
          <p className="mt-1.5 text-sm text-[#475569]">
            Access is scoped server-side to your verified role.
          </p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label htmlFor="email" className="block text-xs font-semibold text-[#334155] mb-1.5">
                Email address
              </label>
              <input
                id="email"
                type="email"
                required
                className="hs-input"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                autoComplete="email"
              />
            </div>

            <div>
              <label htmlFor="password" className="block text-xs font-semibold text-[#334155] mb-1.5">
                Password
              </label>
              <input
                id="password"
                type="password"
                required
                className="hs-input"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
              />
            </div>

            {error && (
              <div className="rounded-lg border border-[#fecaca] bg-[#fef2f2] px-3 py-2 text-xs text-[#991b1b]">
                {error}
              </div>
            )}

            <button type="submit" disabled={loading} className="hs-btn-primary w-full py-2.5">
              {loading ? "Signing in..." : "Sign in"}
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          <div className="mt-6 border-t border-[#e2e8f0] pt-5">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#475569] mb-3">
              <ShieldCheck className="h-3.5 w-3.5 text-[#0f766e]" />
              Quick Demo Accounts
            </div>
            <div className="grid grid-cols-2 gap-2">
              {DEMO_USERS.map((d) => (
                <button
                  key={d.email}
                  type="button"
                  onClick={() => {
                    setEmail(d.email);
                    setPassword(d.pass);
                    setError("");
                  }}
                  className="rounded-lg border border-[#e2e8f0] bg-[#f8fafc] px-2.5 py-2 text-left text-xs font-medium text-[#0f172a] hover:border-[#0f766e] transition-colors cursor-pointer"
                >
                  {d.label}
                </button>
              ))}
            </div>
          </div>

          <p className="mt-6 text-center text-xs text-[#475569]">
            New patient?{" "}
            <Link href="/register" className="font-semibold text-[#0f766e] hover:underline">
              Create an account
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
