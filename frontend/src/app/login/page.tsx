"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Eye, EyeOff, ShieldCheck } from "lucide-react";
import { AuthUser, apiFetch, roleHome, setSession } from "@/lib/api";
import { HealSyncLogo } from "@/components/HealSyncLogo";
import "@/components/UiverseElements.css";

const DEMO_USERS = [
  { label: "Patient (P001)", email: "furatixxx@gmail.com", pass: "Patient@123" },
  { label: "Doctor (D001)", email: "mediconnect.doctor7@gmail.com", pass: "Doctor@123" },
  { label: "Pharmacist", email: "mediconnect.pharma07@gmail.com", pass: "Pharma@123" },
  { label: "Lab Tech", email: "mediconnect.labtech@gmail.com", pass: "LabTech@123" },
  { label: "Admin (Command Centre)", email: "mediconnect.system.agent@gmail.com", pass: "Admin@123" },
];

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("furatixxx@gmail.com");
  const [password, setPassword] = useState("Patient@123");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (loading) return;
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
    <div className="min-h-screen bg-[var(--bg)] text-[var(--ink)] flex flex-col justify-center items-center p-6">
      <div className="w-full max-w-md">
        <Link href="/" className="flex items-center justify-center gap-3 mb-7">
          <HealSyncLogo size={42} className="shadow-lg rounded-[13px]" />
          <span className="hs-font-heading text-2xl font-bold tracking-tight text-[var(--ink)]">
            HealSync AI
          </span>
        </Link>

        <div className="uiv-login-box">
          <p className="uiv-login-title hs-font-heading">Sign In</p>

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

            <div className="uiv-user-box relative">
              <input
                id="password"
                type={showPassword ? "text" : "password"}
                required
                placeholder=" "
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                style={{ paddingRight: "2.5rem" }}
              />
              <label htmlFor="password">Password</label>
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? "Hide password" : "Show password"}
                title={showPassword ? "Hide password" : "Show password"}
                className="absolute right-0 top-1.5 flex h-8 w-8 items-center justify-center rounded-lg text-[#a9b0be] hover:text-[#f28574] transition-colors cursor-pointer"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>

            {error && (
              <div className="mb-4 rounded-lg border border-[#c74747]/50 bg-[#c74747]/15 px-3 py-2 text-xs text-[#fca5a5]">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="uiv-login-submit border border-white/15 rounded-md"
            >
              <span className="uiv-beam" />
              <span className="uiv-beam" />
              <span className="uiv-beam" />
              <span className="uiv-beam" />
              {loading ? "Signing in..." : "Submit"}
            </button>
          </form>

          <div className="mt-7 border-t border-white/10 pt-5">
            <div className="flex items-center gap-1.5 text-[11px] hs-font-label text-[#a9b0be] mb-3">
              <ShieldCheck className="h-3.5 w-3.5 text-[#2e8b67]" />
              Quick Demo Accounts
            </div>
            <div className="grid grid-cols-2 gap-2">
              {DEMO_USERS.map((d, idx) => (
                <button
                  key={d.email}
                  type="button"
                  onClick={() => {
                    setEmail(d.email);
                    setPassword(d.pass);
                    setError("");
                  }}
                  className={`rounded-lg border border-white/15 bg-white/5 px-3 py-2 text-xs font-medium text-[#f7f4ef] hover:border-[#e05a47] hover:bg-[#e05a47]/15 transition-colors cursor-pointer ${
                    idx === DEMO_USERS.length - 1 ? "col-span-2 text-center" : "text-left"
                  }`}
                >
                  {d.label}
                </button>
              ))}
            </div>
          </div>

          <p className="mt-6 text-center text-xs text-[#a9b0be]">
            Don&apos;t have an account?{" "}
            <Link href="/register" className="font-semibold text-[#f28574] hover:underline">
              Sign up!
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
