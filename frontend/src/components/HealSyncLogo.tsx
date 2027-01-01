"use client";

import React from "react";

/**
 * Custom HealSync AI Brand Emblem:
 * Interlocking continuity-of-care rings + geometric clinical cross + golden pulse node
 * framed in Deep Navy (#122647), Terracotta Coral (#E05A47), Sage (#2E8B67) & Gold (#E6B43C).
 */
export function HealSyncLogo({
  size = 36,
  className = "",
}: {
  size?: number;
  className?: string;
}) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={`shrink-0 ${className}`.trim()}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="hs-logo-bg" x1="0" y1="0" x2="48" y2="48" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#122647" />
          <stop offset="100%" stopColor="#0f172a" />
        </linearGradient>
        <linearGradient id="hs-logo-arc" x1="8" y1="8" x2="40" y2="40" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#e05a47" />
          <stop offset="55%" stopColor="#e6b43c" />
          <stop offset="100%" stopColor="#2e8b67" />
        </linearGradient>
      </defs>

      {/* Rounded emblem frame */}
      <rect width="48" height="48" rx="13" fill="url(#hs-logo-bg)" />
      <rect x="0.75" y="0.75" width="46.5" height="46.5" rx="12.25" stroke="url(#hs-logo-arc)" strokeOpacity="0.45" strokeWidth="1.5" />

      {/* Outer continuity ring (broken into 2 flowing synced arcs) */}
      <path
        d="M24 9.5C31.95 9.5 38.4 15.9 38.5 23.85"
        stroke="#e05a47"
        strokeWidth="2.6"
        strokeLinecap="round"
      />
      <path
        d="M24 38.5C16.05 38.5 9.6 32.1 9.5 24.15"
        stroke="#2e8b67"
        strokeWidth="2.6"
        strokeLinecap="round"
      />
      <path
        d="M11.6 16.5C14.1 12.3 18.7 9.5 24 9.5"
        stroke="#e6b43c"
        strokeWidth="1.7"
        strokeLinecap="round"
        strokeOpacity="0.85"
      />
      <path
        d="M36.4 31.5C33.9 35.7 29.3 38.5 24 38.5"
        stroke="#e6b43c"
        strokeWidth="1.7"
        strokeLinecap="round"
        strokeOpacity="0.85"
      />

      {/* Precision geometric medical cross with heartbeat notch */}
      <path
        d="M21.5 16.5H26.5V21.5H31.5V26.5H26.5V31.5H21.5V26.5H16.5V21.5H21.5V16.5Z"
        fill="#faf8f5"
      />
      <path
        d="M15.5 24H19.6L21.7 20.6L24.5 27.6L26.8 24H32.5"
        stroke="#e05a47"
        strokeWidth="1.9"
        strokeLinecap="round"
        strokeLinejoin="round"
      />

      {/* Continuity sync nodes */}
      <circle cx="38.5" cy="24" r="2.2" fill="#e05a47" />
      <circle cx="9.5" cy="24" r="2.2" fill="#2e8b67" />
    </svg>
  );
}

export default HealSyncLogo;
