"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight, Zap, Image as ImageIcon } from "lucide-react";
import "./UiverseElements.css";

/* Brutalist Marquee Button — Uiverse.io by Kaizen0000 */
export function BrutalButton({
  href = "/login",
  label = "Start Care",
  hoverLabel = "HealSync AI",
}: {
  href?: string;
  label?: string;
  hoverLabel?: string;
}) {
  return (
    <Link href={href} className="uiv-brutal-btn" aria-label={label}>
      <div className="uiv-brutal-face uiv-brutal-static">
        <span className="uiv-brutal-text">{label}</span>
        <ArrowRight className="h-5 w-5" strokeWidth={2.5} />
      </div>
      <div className="uiv-brutal-face uiv-brutal-hover">
        <div className="uiv-brutal-marquee">
          {[0, 1].map((half) => (
            <div key={half} className="uiv-brutal-half">
              <span className="uiv-brutal-text">{hoverLabel}</span>
              <Zap className="h-4 w-4 shrink-0" strokeWidth={2.7} />
              <span className="uiv-brutal-text">{hoverLabel}</span>
              <Zap className="h-4 w-4 shrink-0" strokeWidth={2.7} />
            </div>
          ))}
        </div>
      </div>
    </Link>
  );
}

/* Morphing Orbit Button — Uiverse.io by adham_9641 */
export function MorphButton({
  href,
  label = "Launch",
  onClick,
  type = "button",
  className = "",
}: {
  href?: string;
  label?: string;
  onClick?: () => void;
  type?: "button" | "submit";
  className?: string;
}) {
  const inner = (
    <>
      <span className="uiv-morph-fill" />
      <span className="uiv-morph-text">
        {label.split("").map((ch, i) => (
          <span key={i} style={{ ["--i" as string]: i }}>
            {ch === " " ? "\u00A0" : ch}
          </span>
        ))}
      </span>
      <span className="uiv-orbit-dots" aria-hidden="true">
        <span />
        <span />
        <span />
        <span />
      </span>
      <span className="uiv-corners" aria-hidden="true">
        <span />
        <span />
        <span />
        <span />
      </span>
    </>
  );

  if (href) {
    return (
      <Link href={href} className={`uiv-morph-btn ${className}`.trim()}>
        {inner}
      </Link>
    );
  }
  return (
    <button type={type} onClick={onClick} className={`uiv-morph-btn ${className}`.trim()}>
      {inner}
    </button>
  );
}

/* Doodle File Upload Dropzone — Uiverse.io by mamyapro123 */
export function DoodleFileUpload({
  accept = ".pdf,.png,.jpg,.jpeg",
  label = "Choose a report",
  fileName,
  onChange,
}: {
  accept?: string;
  label?: string;
  fileName?: string;
  onChange: (file: File | null) => void;
}) {
  return (
    <label className="uiv-doodle-upload" tabIndex={0}>
      <input
        type="file"
        accept={accept}
        className="hidden"
        onChange={(e) => onChange(e.target.files?.[0] || null)}
      />
      <div className="uiv-doodle-folder">
        <div className="uiv-folder-back">
          <div className="uiv-folder-tab" />
        </div>
        <div className="uiv-doodle-papers">
          <div className="uiv-paper f1">
            <div className="uiv-scribble" />
            <div className="uiv-scribble" style={{ width: "60%" }} />
            <div className="uiv-scribble" />
          </div>
          <div className="uiv-paper f2 flex items-center justify-center text-[#123b35]">
            <ImageIcon className="h-5 w-5" />
          </div>
        </div>
        <div className="uiv-folder-front">
          <span className="text-[11px] font-bold tracking-wide uppercase">PDF / IMG</span>
        </div>
      </div>
      <div className="uiv-doodle-btn">
        {fileName ? fileName.slice(0, 18) : label}
      </div>
    </label>
  );
}

/* 3D Dial Combination Loader — Uiverse.io by dexter-st */
const DIAL_COLUMNS = [
  ["H", "Q", "M", "I", "L", "T", "C", "H", "R", "A"],
  ["E", "R", "C", "H", "O", "I", "Q", "M", "A", "T"],
  ["A", "T", "I", "Q", "A", "C", "H", "R", "M", "A"],
  ["L", "M", "R", "A", "D", "Q", "T", "I", "H", "C"],
  ["S", "C", "H", "R", "I", "M", "A", "T", "Q", "I"],
  ["Y", "A", "Q", "C", "N", "H", "I", "T", "M", "R"],
  ["N", "I", "T", "M", "G", "A", "R", "C", "Q", "H"],
];

export function DialLoader({ label = "Loading HealSync AI..." }: { label?: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-4 py-8" role="status" aria-label={label}>
      <div className="uiv-dial-lock">
        {DIAL_COLUMNS.map((faces, colIdx) => (
          <div className="uiv-dial" key={colIdx}>
            <div className="uiv-nonagon" style={{ ["--i" as string]: colIdx }}>
              {faces.map((ch, fIdx) => (
                <div className={`uiv-dial-face uiv-dial-face-${fIdx}`} key={fIdx}>
                  {ch}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
      <p className="text-xs font-medium text-[var(--muted)]">{label}</p>
    </div>
  );
}

/* Neon Tactile Switch — Uiverse.io by preet_7613 */
export function NeonSwitch({
  checked,
  onChange,
  label = "Toggle",
  large = false,
  className = "",
}: {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label?: string;
  large?: boolean;
  className?: string;
}) {
  return (
    <label
      className={`uiv-switch ${large ? "uiv-switch-lg" : ""} ${className}`.trim()}
      title={label}
    >
      <input
        className="uiv-switch__input"
        type="checkbox"
        role="switch"
        aria-label={label}
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
      />
      <span className="uiv-switch__base-outer" />
      <span className="uiv-switch__base-inner" />
      <svg className="uiv-switch__base-neon" viewBox="0 0 40 24" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
        <defs>
          <linearGradient id="hs-neon-g1" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#6fd1ad" />
            <stop offset="100%" stopColor="#4c8a7b" />
          </linearGradient>
        </defs>
        <path
          fill="none"
          stroke="url(#hs-neon-g1)"
          strokeWidth="1.2"
          strokeLinecap="round"
          d="m.5,12C.5,5.649,5.649.5,12,.5h16c6.351,0,11.5,5.149,11.5,11.5s-5.149,11.5-11.5,11.5H12C5.649,23.5.5,18.351.5,12Z"
        />
      </svg>
      <span className="uiv-switch__knob-container">
        <span className="uiv-switch__knob" />
      </span>
      <span className="uiv-switch__led" />
    </label>
  );
}
