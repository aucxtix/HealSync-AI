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
    phone: "",
    password: "",
    location: "Mumbai",
    language: "English",
    blood_group: "",
    allergies: "",
    medical_history: "",
    current_symptoms: "",
  });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (loading) return;
    setError("");

    const digits = form.phone.replace(/\D/g, "");
    if (digits.length < 10 || digits.length > 15) {
      setError("Please enter a valid 10 to 15 digit phone number (e.g., +91 9876543210).");
      return;
    }
    if (!form.location.trim()) {
      setError("Please enter your city / location.");
      return;
    }
    if (!form.blood_group) {
      setError("Please select your blood group.");
      return;
    }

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
      <div className="w-full max-w-xl">
        <Link href="/" className="flex items-center justify-center gap-3 mb-7">
          <HealSyncLogo size={42} className="shadow-lg rounded-[13px]" />
          <span className="hs-font-heading text-2xl font-bold tracking-tight text-[var(--ink)]">HealSync AI</span>
        </Link>

        <div className="uiv-login-box">
          <p className="uiv-login-title hs-font-heading">Patient Sign Up</p>

          <form onSubmit={handleSubmit}>
            <div className="grid gap-x-5 sm:grid-cols-2">
              <div className="uiv-user-box sm:col-span-2">
                <input
                  required
                  placeholder=" "
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                />
                <label>Full Name *</label>
              </div>

              <div className="uiv-user-box">
                <input
                  type="email"
                  required
                  placeholder=" "
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                />
                <label>Email Address *</label>
              </div>

              <div className="uiv-user-box">
                <input
                  type="tel"
                  required
                  placeholder=" "
                  value={form.phone}
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                />
                <label>Phone Number *</label>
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
                <label>Password (min 8 chars) *</label>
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
                <input
                  required
                  placeholder=" "
                  value={form.location}
                  onChange={(e) => setForm({ ...form, location: e.target.value })}
                />
                <label>City / Location *</label>
              </div>

              <div className="uiv-user-box">
                <select
                  required
                  value={form.language}
                  onChange={(e) => setForm({ ...form, language: e.target.value })}
                >
                  <option value="English">English</option>
                  <option value="Hindi">Hindi</option>
                  <option value="Marathi">Marathi</option>
                  <option value="Kannada">Kannada</option>
                </select>
                <label>Preferred Language *</label>
              </div>

              <div className="uiv-user-box">
                <select
                  required
                  value={form.blood_group}
                  onChange={(e) => setForm({ ...form, blood_group: e.target.value })}
                >
                  <option value="">Select Blood Group</option>
                  <option value="A+">A+</option>
                  <option value="A-">A-</option>
                  <option value="B+">B+</option>
                  <option value="B-">B-</option>
                  <option value="AB+">AB+</option>
                  <option value="AB-">AB-</option>
                  <option value="O+">O+</option>
                  <option value="O-">O-</option>
                </select>
                <label>Blood Group *</label>
              </div>

              <div className="uiv-user-box">
                <input
                  placeholder=" "
                  value={form.allergies}
                  onChange={(e) => setForm({ ...form, allergies: e.target.value })}
                />
                <label>Allergies (optional)</label>
              </div>

              <div className="uiv-user-box sm:col-span-2">
                <input
                  placeholder=" "
                  value={form.medical_history}
                  onChange={(e) => setForm({ ...form, medical_history: e.target.value })}
                />
                <label>Existing Conditions / Medical History (optional)</label>
              </div>

              <div className="uiv-user-box sm:col-span-2">
                <input
                  placeholder=" "
                  value={form.current_symptoms}
                  onChange={(e) => setForm({ ...form, current_symptoms: e.target.value })}
                />
                <label>Current Symptoms / Reason for Visit (optional)</label>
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
