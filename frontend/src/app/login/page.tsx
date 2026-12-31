"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Activity, ShieldCheck } from "lucide-react";
import { AuthUser, apiFetch, roleHome, setSession } from "@/lib/api";
import "@/components/UiverseElements.css";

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
    <div className="min-h-screen bg-gradient-to-br from-[#0c1815] via-[#12221e] to-[#151c1a] flex flex-col justify-center items-center p-6">
      <div className="w-full max-w-md">
        <Link href="/" className="flex items-center justify-center gap-2.5 mb-7">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#4c8a7b] to-[#1d5147] text-white shadow-lg">
            <Activity className="h-5 w-5" />
          </span>
          <span className="text-xl font-bold tracking-tight text-[#f0f3ee]">HealSync AI</span>
        </Link>

        <div className="uiv-login-box">
          <p className="uiv-login-title">Sign In</p>

          <form onSubmit={handleSubmit}>
            <div className="uiv-user-box">
              <input
                id="email"
                type="email"
                required
                placeholder=" "
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                autoComplete="email"
              />
              <label htmlFor="email">Email Address</label>
            </div>

            <div className="uiv-user-box">
              <input
                id="password"
                type="password"
                required
                placeholder=" "
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
              />
              <label htmlFor="password">Password</label>
            </div>

            {error && (
              <div className="mb-4 rounded-lg border border-[#c74747]/50 bg-[#c74747]/15 px-3 py-2 text-xs text-[#fca5a5]">
                {error}
              </div>
            )}

            <button type="submit" disabled={loading} className="uiv-login-submit">
              <span className="uiv-beam" />
              <span className="uiv-beam" />
              <span className="uiv-beam" />
              <span className="uiv-beam" />
              {loading ? "Signing in..." : "Submit"}
            </button>
          </form>

          <div className="mt-7 border-t border-white/10 pt-5">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#a6b2aa] mb-3">
              <ShieldCheck className="h-3.5 w-3.5 text-[#7ec2b1]" />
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
                  className="rounded-lg border border-white/15 bg-white/5 px-2.5 py-2 text-left text-xs font-medium text-[#f0f3ee] hover:border-[#7ec2b1] hover:bg-[#4c8a7b]/20 transition-colors cursor-pointer"
                >
                  {d.label}
                </button>
              ))}
            </div>
          </div>

          <p className="mt-6 text-center text-xs text-[#a6b2aa]">
            Don&apos;t have an account?{" "}
            <Link href="/register" className="font-semibold text-[#7ec2b1] hover:underline">
              Sign up!
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
