"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Eye, EyeOff } from "lucide-react";
import { AuthUser, apiFetch, setSession } from "@/lib/api";
import { HealSyncLogo } from "@/components/HealSyncLogo";
import "@/components/UiverseElements.css";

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
  const [showPassword, setShowPassword] = useState(false);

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
    <div className="min-h-screen bg-[var(--bg)] text-[var(--ink)] flex flex-col justify-center items-center p-6">
      <div className="w-full max-w-lg">
        <Link href="/" className="flex items-center justify-center gap-3 mb-7">
          <HealSyncLogo size={42} className="shadow-lg rounded-[13px]" />
          <span className="hs-font-heading text-2xl font-bold tracking-tight text-[var(--ink)]">HealSync AI</span>
        </Link>

        <div className="uiv-login-box">
          <p className="uiv-login-title hs-font-heading">Patient Sign Up</p>

          <form onSubmit={handleSubmit}>
            <div className="grid gap-x-5 sm:grid-cols-2">
              <div className="uiv-user-box sm:col-span-2">
                <input required placeholder=" " value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
                <label>Full Name</label>
              </div>
              <div className="uiv-user-box sm:col-span-2">
                <input type="email" required placeholder=" " value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
                <label>Email Address</label>
              </div>
              <div className="uiv-user-box sm:col-span-2 relative">
                <input
                  type={showPassword ? "text" : "password"}
                  minLength={8}
                  required
                  placeholder=" "
                  value={form.password}
                  onChange={(e) => setForm({ ...form, password: e.target.value })}
                  style={{ paddingRight: "2.5rem" }}
                />
                <label>Password (min 8 chars)</label>
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="absolute right-0 top-1.5 flex h-8 w-8 items-center justify-center rounded-lg text-[#a9b0be] hover:text-[#f28574] transition-colors cursor-pointer"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
              <div className="uiv-user-box">
                <input placeholder=" " value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} />
                <label>City / Location</label>
              </div>
              <div className="uiv-user-box">
                <select value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value })}>
                  <option value="English">English</option>
                  <option value="Hindi">Hindi</option>
                  <option value="Marathi">Marathi</option>
                  <option value="Kannada">Kannada</option>
                </select>
                <label>Preferred Language</label>
              </div>
              <div className="uiv-user-box">
                <input placeholder=" " value={form.emergency_contact_name} onChange={(e) => setForm({ ...form, emergency_contact_name: e.target.value })} />
                <label>Emergency Contact</label>
              </div>
              <div className="uiv-user-box">
                <input type="email" placeholder=" " value={form.emergency_contact_email} onChange={(e) => setForm({ ...form, emergency_contact_email: e.target.value })} />
                <label>Emergency Email</label>
              </div>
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
              {loading ? "Creating account..." : "Create Account"}
            </button>
          </form>

          <p className="mt-6 text-center text-xs text-[#a6b2aa]">
            Already registered?{" "}
            <Link href="/login" className="font-semibold text-[#7ec2b1] hover:underline">
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
