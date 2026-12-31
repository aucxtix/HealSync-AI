"use client";

import React, { useState } from "react";
import { Check, Loader2, XCircle } from "lucide-react";

type Variant = "primary" | "secondary" | "destructive" | "success" | "ghost";
type Phase = "idle" | "loading" | "success" | "error";

/**
 * Full-lifecycle action button: IDLE -> LOADING -> SUCCESS / ERROR.
 * Waits for the real async backend call before ever displaying success.
 */
export function ActionButton({
  children,
  onAction,
  variant = "primary",
  className = "",
  disabled = false,
  successLabel = "Saved",
}: {
  children: React.ReactNode;
  onAction: () => Promise<void>;
  variant?: Variant;
  className?: string;
  disabled?: boolean;
  successLabel?: string;
}) {
  const [phase, setPhase] = useState<Phase>("idle");

  const variantCls: Record<Variant, string> = {
    primary: "hs-btn-primary",
    secondary: "hs-btn-teal",
    destructive: "hs-btn-danger",
    success: "bg-[#38866b] text-white hover:opacity-90 rounded-[10px] px-4 py-2 text-sm font-semibold inline-flex items-center gap-2 cursor-pointer",
    ghost: "hs-btn-ghost",
  };

  async function handleClick() {
    if (phase === "loading" || disabled) return;
    setPhase("loading");
    try {
      await onAction();
      setPhase("success");
      setTimeout(() => setPhase("idle"), 1800);
    } catch {
      setPhase("error");
      setTimeout(() => setPhase("idle"), 2400);
    }
  }

  return (
    <button
      type="button"
      onClick={handleClick}
      disabled={disabled || phase === "loading"}
      className={`${variantCls[variant]} ${className}`}
    >
      {phase === "loading" && <Loader2 className="h-4 w-4 animate-spin" />}
      {phase === "success" && <Check className="h-4 w-4" />}
      {phase === "error" && <XCircle className="h-4 w-4" />}
      <span>
        {phase === "loading" ? "Working..." : phase === "success" ? successLabel : phase === "error" ? "Failed" : children}
      </span>
    </button>
  );
}
