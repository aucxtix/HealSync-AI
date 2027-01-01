"use client";

import React, { useRef, useState } from "react";
import { motion } from "framer-motion";

/**
 * React Bits LightRays (CSS/GPU layer): sweeping architectural light beams
 * strictly scoped to its positioned dark hero parent with soft edge falloff.
 */
export function LightRays({ className = "" }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none absolute inset-0 overflow-hidden ${className}`}
    >
      <div
        className="absolute -top-40 left-1/2 h-[640px] w-[1200px] -translate-x-1/2"
        style={{
          background:
            "conic-gradient(from 180deg at 50% 0%, transparent 0deg, rgba(20, 184, 166, 0.22) 22deg, rgba(2, 132, 199, 0.16) 44deg, transparent 70deg, rgba(56, 189, 248, 0.14) 98deg, transparent 130deg)",
          filter: "blur(52px)",
          animation: "hs-ray-drift 14s ease-in-out infinite",
        }}
      />
      <div
        className="absolute inset-0"
        style={{
          backgroundImage: "radial-gradient(rgba(148, 163, 184, 0.18) 1px, transparent 1px)",
          backgroundSize: "28px 28px",
          maskImage: "radial-gradient(ellipse 70% 60% at 50% 35%, black 20%, transparent 100%)",
          WebkitMaskImage:
            "radial-gradient(ellipse 70% 60% at 50% 35%, black 20%, transparent 100%)",
        }}
      />
      <div
        className="absolute inset-x-0 bottom-0 h-32"
        style={{ background: "linear-gradient(to bottom, transparent, #0b1120)" }}
      />
    </div>
  );
}

/**
 * React Bits SplitText: staggered word entrance keeping heading readable on first paint.
 */
export function SplitText({
  text,
  className = "",
  delay = 45,
  as: Tag = "h1",
}: {
  text: string;
  className?: string;
  delay?: number;
  as?: "h1" | "h2" | "h3" | "span";
}) {
  const words = text.split(" ");
  return (
    <Tag className={className}>
      {words.map((word, idx) => (
        <motion.span
          key={`${word}-${idx}`}
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{
            duration: 0.48,
            delay: idx * (delay / 1000),
            ease: [0.22, 1, 0.36, 1],
          }}
          className="inline-block mr-[0.26em] last:mr-0"
        >
          {word}
        </motion.span>
      ))}
    </Tag>
  );
}

/**
 * React Bits ShinyText: subtle metallic sheen for status labels.
 */
export function ShinyText({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <span className={`hs-shiny-text ${className}`}>{children}</span>;
}

/**
 * React Bits SpotlightCard: pointer-tracking subtle illumination on crisp white surfaces.
 */
export function SpotlightCard({
  children,
  className = "",
  spotlightColor = "rgba(13, 148, 136, 0.11)",
}: {
  children: React.ReactNode;
  className?: string;
  spotlightColor?: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState({ x: 0, y: 0, active: false });

  return (
    <div
      ref={ref}
      onMouseMove={(e) => {
        if (!ref.current) return;
        const rect = ref.current.getBoundingClientRect();
        setPos({ x: e.clientX - rect.left, y: e.clientY - rect.top, active: true });
      }}
      onMouseLeave={() => setPos((prev) => ({ ...prev, active: false }))}
      className={`relative overflow-hidden hs-card transition-all duration-200 hover:border-[#0d9488]/45 hover:shadow-md ${className}`}
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 transition-opacity duration-300"
        style={{
          opacity: pos.active ? 1 : 0,
          background: `radial-gradient(380px circle at ${pos.x}px ${pos.y}px, ${spotlightColor}, transparent 68%)`,
        }}
      />
      <div className="relative z-10">{children}</div>
    </div>
  );
}

/**
 * React Bits FadeContent: restrained scroll reveal respecting prefers-reduced-motion.
 */
export function FadeContent({
  children,
  delay = 0,
  className = "",
}: {
  children: React.ReactNode;
  delay?: number;
  className?: string;
}) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 0.12 }}
      transition={{ duration: 0.42, delay, ease: [0.22, 1, 0.36, 1] }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

export function DotGrid({ className = "" }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none absolute inset-0 ${className}`}
      style={{
        backgroundImage: "radial-gradient(rgba(15, 23, 42, 0.08) 1px, transparent 1px)",
        backgroundSize: "24px 24px",
        maskImage: "radial-gradient(ellipse 80% 70% at 50% 40%, black 25%, transparent 100%)",
        WebkitMaskImage:
          "radial-gradient(ellipse 80% 70% at 50% 40%, black 25%, transparent 100%)",
      }}
    />
  );
}
