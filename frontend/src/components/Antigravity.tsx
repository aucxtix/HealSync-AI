"use client";

import React, { useEffect, useRef } from "react";

interface Particle {
  x: number;
  y: number;
  bx: number;
  by: number;
  vx: number;
  vy: number;
  size: number;
  color: string;
  angle: number;
  speed: number;
  depth: number;
}

const PALETTE = ["#e05a47", "#1b3b6f", "#2e8b67", "#e6b43c", "#4c8a7b"];

export default function Antigravity({
  count = 90,
  magnetRadius = 170,
  ringRadius = 68,
  className = "",
}: {
  count?: number;
  magnetRadius?: number;
  ringRadius?: number;
  className?: string;
}) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const parent = canvas.parentElement;
    if (!parent) return;

    let w = 0;
    let h = 0;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);
    let raf = 0;
    let particles: Particle[] = [];
    const mouse = { x: -9999, y: -9999, active: false };

    const initParticles = () => {
      particles = Array.from({ length: count }, (_, i) => {
        const bx = Math.random() * w;
        const by = Math.random() * h;
        return {
          x: bx,
          y: by,
          bx,
          by,
          vx: 0,
          vy: 0,
          size: 1.8 + Math.random() * 2.8,
          color: PALETTE[i % PALETTE.length],
          angle: Math.random() * Math.PI * 2,
          speed: 0.004 + Math.random() * 0.009,
          depth: 0.55 + Math.random() * 0.7,
        };
      });
    };

    const resize = () => {
      const rect = parent.getBoundingClientRect();
      w = Math.max(1, Math.floor(rect.width));
      h = Math.max(1, Math.floor(rect.height));
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      canvas.style.width = `${w}px`;
      canvas.style.height = `${h}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      initParticles();
    };

    const onMove = (e: PointerEvent) => {
      const rect = parent.getBoundingClientRect();
      mouse.x = e.clientX - rect.left;
      mouse.y = e.clientY - rect.top;
      mouse.active =
        mouse.x >= 0 && mouse.x <= rect.width && mouse.y >= 0 && mouse.y <= rect.height;
    };
    const onLeave = () => {
      mouse.active = false;
    };

    const tick = (t: number) => {
      ctx.clearRect(0, 0, w, h);
      const time = t * 0.001;

      for (const p of particles) {
        p.angle += p.speed;
        const floatX = p.bx + Math.sin(time * 0.55 * p.depth + p.angle) * 18;
        const floatY = p.by + Math.cos(time * 0.48 * p.depth + p.angle) * 14;

        let tx = floatX;
        let ty = floatY;

        if (mouse.active && !reduced) {
          const dx = p.x - mouse.x;
          const dy = p.y - mouse.y;
          const dist = Math.hypot(dx, dy);
          if (dist < magnetRadius && dist > 0.01) {
            // Pull particles gently onto a hovering zero-gravity ring around the cursor
            const a = Math.atan2(dy, dx) + 0.015;
            const wave = Math.sin(time * 2.4 + a * 3) * 8;
            const r = ringRadius + wave;
            tx = mouse.x + Math.cos(a) * r;
            ty = mouse.y + Math.sin(a) * r;
          }
        }

        p.vx += (tx - p.x) * 0.05;
        p.vy += (ty - p.y) * 0.05;
        p.vx *= 0.84;
        p.vy *= 0.84;
        p.x += p.vx;
        p.y += p.vy;

        // Draw rounded capsule / dot
        ctx.save();
        ctx.translate(p.x, p.y);
        const speed = Math.hypot(p.vx, p.vy);
        ctx.rotate(Math.atan2(p.vy, p.vx));
        ctx.globalAlpha = 0.28 + Math.min(speed * 0.14, 0.52);
        ctx.fillStyle = p.color;
        ctx.beginPath();
        const stretch = Math.min(speed * 1.4, 8);
        ctx.roundRect(-p.size - stretch / 2, -p.size / 2, p.size * 2 + stretch, p.size, p.size);
        ctx.fill();
        ctx.restore();
      }

      if (!reduced) raf = requestAnimationFrame(tick);
    };

    resize();
    raf = requestAnimationFrame(tick);

    const ro = new ResizeObserver(resize);
    ro.observe(parent);
    window.addEventListener("pointermove", onMove, { passive: true });
    parent.addEventListener("pointerleave", onLeave);

    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      window.removeEventListener("pointermove", onMove);
      parent.removeEventListener("pointerleave", onLeave);
    };
  }, [count, magnetRadius, ringRadius]);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className={`pointer-events-none absolute inset-0 h-full w-full ${className}`.trim()}
    />
  );
}
