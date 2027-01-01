'use client';

import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { gsap } from 'gsap';

import './TextLoop.css';

const VIEW_W = 1200;
const VIEW_H = 260;
const CX = VIEW_W / 2;
const CY = VIEW_H / 2;
const EDGE_PAD = 6;
const FADE_STEPS = 8;
const MAX_FLING = 2600;
const MAX_BOOST = 1600;

const useIsomorphicLayoutEffect = typeof window !== 'undefined' ? useLayoutEffect : useEffect;

const smootherstep = t => t * t * t * (t * (t * 6 - 15) + 10);
const clamp = (v, min, max) => Math.min(max, Math.max(min, v));
const wrap = (v, length) => ((v % length) + length) % length;

const buildPath = (shape, curviness, ribbonWidth, mirrored = false) => {
  const c = Math.max(0, curviness);
  const room = Math.max(20, CY - Math.max(0, ribbonWidth) / 2 - EDGE_PAD);
  const flip = mirrored ? -1 : 1;

  if (shape === 'line') return `M -320 ${CY} L ${VIEW_W + 320} ${CY}`;
  const a = Math.min(c * 1.4, room * 1.4) * flip;
  return `M -320 ${CY} Q -160 ${CY - a} 0 ${CY} T 320 ${CY} T 640 ${CY} T 960 ${CY} T 1280 ${CY} T ${VIEW_W + 320} ${CY}`;
};

const buildFade = edgeFade => {
  const width = Math.min(1, Math.max(0, edgeFade)) * 0.25;
  if (width <= 0) return [];
  const stops = [];
  for (let i = 0; i <= FADE_STEPS; i++) {
    const t = i / FADE_STEPS;
    stops.push({ offset: t * width, opacity: smootherstep(t) });
  }
  for (let i = FADE_STEPS; i >= 0; i--) {
    const t = i / FADE_STEPS;
    stops.push({ offset: 1 - t * width, opacity: smootherstep(t) });
  }
  return stops;
};

const parseHex = value => {
  const match = /^#?([\da-f]{3}|[\da-f]{6})$/i.exec(String(value || '').trim());
  if (!match) return null;
  const hex = match[1].length === 3 ? match[1].replace(/./g, ch => ch + ch) : match[1];
  return [0, 2, 4].map(i => parseInt(hex.slice(i, i + 2), 16));
};

const inkOn = color => {
  const rgb = parseHex(color);
  if (!rgb) return '#ffffff';
  const [r, g, b] = rgb.map(v => {
    const c = v / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.25 ? '#0f172a' : '#faf8f5';
};

const TextLoop = ({
  text = 'HealSync AI',
  shape = 'wave',
  speed = 70,
  direction = 'forward',
  separator = '✦',
  curviness = 32,
  tilt = 0,
  fontSize = 26,
  fontWeight = 700,
  letterSpacing = 3,
  uppercase = true,
  color,
  ribbon = true,
  ribbonColor = '#1b3b6f',
  ribbonWidth = 56,
  edgeFade = 0.25,
  pauseOnHover = true,
  cross = true,
  crossColor = '#e05a47',
  crossAngle = 8,
  draggable = true,
  scrollBoost = 0.4,
  outline = false,
  outlineWidth = 1.5,
  className = '',
  style = {}
}) => {
  const rootRef = useRef(null);
  const svgRef = useRef(null);
  const pathRef = useRef(null);
  const crossPathRef = useRef(null);
  const measureRef = useRef(null);
  const headRef = useRef(null);
  const tailRef = useRef(null);
  const crossHeadRef = useRef(null);
  const crossTailRef = useRef(null);
  const progressRef = useRef(0);

  const [metrics, setMetrics] = useState({ length: 0, reps: 1, crossLength: 0, crossReps: 1 });

  const rawId = useId();
  const pathId = `text-loop-${rawId.replace(/[^a-zA-Z0-9_-]/g, '')}`;
  const crossId = `${pathId}-cross`;
  const fadeId = `${pathId}-fade`;
  const maskId = `${pathId}-mask`;

  const d = useMemo(() => buildPath(shape, curviness, ribbonWidth, false), [shape, curviness, ribbonWidth]);
  const crossD = useMemo(() => (cross ? buildPath(shape, curviness, ribbonWidth, true) : ''), [cross, shape, curviness, ribbonWidth]);
  const fade = useMemo(() => buildFade(edgeFade), [edgeFade]);
  const fill = color || (ribbon ? inkOn(ribbonColor) : 'currentColor');
  const crossFill = ribbon ? inkOn(crossColor) : crossColor || 'currentColor';

  const half = cross ? crossAngle / 2 : 0;
  const mainTransform = tilt + half ? `rotate(${tilt + half} ${CX} ${CY})` : undefined;
  const crossTransform = tilt - half ? `rotate(${tilt - half} ${CX} ${CY})` : undefined;

  const unit = useMemo(() => {
    const base = uppercase ? String(text).toUpperCase() : String(text);
    const gap = separator ? `\u00A0${separator}\u00A0` : '\u00A0\u00A0\u00A0';
    return `${base}${gap}`;
  }, [text, separator, uppercase]);

  const textStyle = useMemo(
    () => ({ fontSize: `${fontSize}px`, fontWeight, letterSpacing: `${letterSpacing}px` }),
    [fontSize, fontWeight, letterSpacing]
  );

  useIsomorphicLayoutEffect(() => {
    const pathEl = pathRef.current;
    const measureEl = measureRef.current;
    if (!pathEl || !measureEl) return undefined;

    let cancelled = false;
    const measure = () => {
      if (cancelled) return;
      let length = 0;
      let unitWidth = 0;
      let crossLength = 0;
      try {
        length = pathEl.getTotalLength();
        unitWidth = measureEl.getComputedTextLength();
        crossLength = crossPathRef.current ? crossPathRef.current.getTotalLength() : 0;
      } catch {
        return;
      }
      if (!length) return;
      const repsFor = total => (unitWidth > 0 ? Math.max(1, Math.round(total / unitWidth)) : 1);
      setMetrics({ length, reps: repsFor(length), crossLength, crossReps: repsFor(crossLength) });
    };

    measure();
    if (typeof document !== 'undefined' && document.fonts?.ready) {
      document.fonts.ready.then(measure).catch(() => {});
    }
    return () => {
      cancelled = true;
    };
  }, [d, crossD, unit, fontSize, fontWeight, letterSpacing]);

  useIsomorphicLayoutEffect(() => {
    const { length, crossLength } = metrics;
    const head = headRef.current;
    const tail = tailRef.current;
    const root = rootRef.current;
    const svg = svgRef.current;
    if (!head || !tail || !root || !svg || !length) return undefined;

    const crossHead = crossHeadRef.current;
    const crossTail = crossTailRef.current;
    const crossPaths = cross && crossHead && crossTail && crossLength > 0 ? [crossHead, crossTail] : null;

    let travel = progressRef.current * length;
    const apply = () => {
      const offset = wrap(travel, length);
      progressRef.current = offset / length;
      head.setAttribute('startOffset', String(offset));
      tail.setAttribute('startOffset', String(offset - length));
      if (crossPaths) {
        const crossOffset = wrap(-travel, crossLength);
        crossPaths[0].setAttribute('startOffset', String(crossOffset));
        crossPaths[1].setAttribute('startOffset', String(crossOffset - crossLength));
      }
    };
    apply();

    const reduced = Boolean(window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches);
    const sign = direction === 'reverse' ? -1 : 1;
    const base = reduced ? 0 : Math.max(0, speed) * sign;
    const hover = { scale: 1 };
    let fling = 0;
    let boost = 0;
    let scrollVelocity = 0;
    let scrollAt = 0;
    let scrollPos = 0;
    let dragging = false;
    let pointerId = null;
    let lastX = 0;
    let lastT = 0;
    let velocity = 0;
    let running = false;

    const tick = (_, deltaMs) => {
      if (dragging) return;
      const dt = Math.min(0.05, deltaMs / 1000);
      fling *= Math.exp(-dt / 0.55);
      if (scrollBoost > 0 && !reduced) {
        if (performance.now() - scrollAt > 90) scrollVelocity *= Math.exp(-dt / 0.12);
        const target = clamp(scrollVelocity * scrollBoost * 0.25 * sign, -MAX_BOOST, MAX_BOOST);
        boost += (target - boost) * (1 - Math.exp(-dt / 0.18));
      }
      const v = base * hover.scale + fling + boost;
      if (Math.abs(v) < 0.01) return;
      travel += v * dt;
      apply();
    };

    const start = () => { if (!running && !reduced) { running = true; gsap.ticker.add(tick); } };
    const stop = () => { if (running) { running = false; gsap.ticker.remove(tick); } };
    const onEnter = e => { if (e.pointerType !== 'touch') gsap.to(hover, { scale: 0, duration: 0.45, ease: 'power2.out', overwrite: true }); };
    const onLeave = () => gsap.to(hover, { scale: 1, duration: 0.7, ease: 'power2.inOut', overwrite: true });

    const onDown = e => {
      if (e.pointerType === 'mouse' && e.button !== 0) return;
      dragging = true; pointerId = e.pointerId; root.setPointerCapture?.(e.pointerId);
      lastX = e.clientX; lastT = performance.now(); velocity = base * hover.scale;
    };
    const onMove = e => {
      if (!dragging || e.pointerId !== pointerId) return;
      const now = performance.now();
      const scale = VIEW_W / (svg.getBoundingClientRect().width || VIEW_W);
      const delta = (e.clientX - lastX) * scale;
      travel += delta; apply();
      velocity = velocity * 0.6 + (delta / (Math.max(1, now - lastT) / 1000)) * 0.4;
      lastX = e.clientX; lastT = now;
    };
    const onUp = e => {
      if (!dragging || e.pointerId !== pointerId) return;
      dragging = false; pointerId = null;
      if (!reduced) fling = clamp(velocity, -MAX_FLING, MAX_FLING) - base * hover.scale;
    };
    const onScroll = () => {
      const now = performance.now();
      const pos = window.scrollY;
      if (now - scrollAt > 200) { scrollPos = pos; scrollAt = now; return; }
      scrollVelocity = scrollVelocity * 0.5 + ((pos - scrollPos) / (Math.max(8, now - scrollAt) / 1000)) * 0.5;
      scrollPos = pos; scrollAt = now;
    };

    if (pauseOnHover) { root.addEventListener('pointerenter', onEnter); root.addEventListener('pointerleave', onLeave); }
    if (draggable) {
      root.addEventListener('pointerdown', onDown); root.addEventListener('pointermove', onMove);
      root.addEventListener('pointerup', onUp); root.addEventListener('pointercancel', onUp);
    }
    if (scrollBoost > 0 && !reduced) window.addEventListener('scroll', onScroll, { passive: true });

    const observer = typeof IntersectionObserver !== 'undefined' ? new IntersectionObserver(([entry]) => (entry.isIntersecting ? start() : stop())) : null;
    if (observer) observer.observe(root); else start();

    return () => {
      observer?.disconnect(); stop(); gsap.killTweensOf(hover);
      root.removeEventListener('pointerenter', onEnter); root.removeEventListener('pointerleave', onLeave);
      root.removeEventListener('pointerdown', onDown); root.removeEventListener('pointermove', onMove);
      root.removeEventListener('pointerup', onUp); root.removeEventListener('pointercancel', onUp);
      window.removeEventListener('scroll', onScroll);
    };
  }, [metrics, speed, direction, pauseOnHover, draggable, scrollBoost, cross]);

  const loopText = unit.repeat(metrics.reps);
  const crossText = unit.repeat(metrics.crossReps);
  const paint = ink => (outline ? { fill: 'none', stroke: ink, strokeWidth: outlineWidth } : { fill: ink });

  return (
    <div ref={rootRef} className={`text-loop ${draggable ? 'text-loop--draggable' : ''} ${className}`.trim()} style={style}>
      <svg ref={svgRef} className="text-loop-svg" viewBox={`0 0 ${VIEW_W} ${VIEW_H}`} preserveAspectRatio="xMidYMid meet" role="img" aria-label={text}>
        <defs>
          {fade.length > 0 && (
            <linearGradient id={fadeId} x1="0" y1="0" x2="1" y2="0">
              {fade.map((s, i) => <stop key={i} offset={s.offset} stopColor="#ffffff" stopOpacity={s.opacity} />)}
            </linearGradient>
          )}
          {fade.length > 0 && (
            <mask id={maskId} maskUnits="userSpaceOnUse" x="0" y="0" width={VIEW_W} height={VIEW_H}>
              <rect width={VIEW_W} height={VIEW_H} fill={`url(#${fadeId})`} />
            </mask>
          )}
        </defs>
        <text ref={measureRef} className="text-loop-measure" style={textStyle} aria-hidden="true">{unit}</text>
        <g mask={fade.length > 0 ? `url(#${maskId})` : undefined}>
          {cross && (
            <g transform={crossTransform}>
              <path ref={crossPathRef} id={crossId} d={crossD} fill="none" stroke={ribbon ? crossColor : 'none'} strokeWidth={ribbon ? ribbonWidth : 0} strokeLinecap="round" />
              <text className="text-loop-text" style={textStyle} {...paint(crossFill)} dominantBaseline="central" aria-hidden="true" textLength={metrics.crossLength || undefined} lengthAdjust="spacing">
                <textPath ref={crossHeadRef} href={`#${crossId}`} startOffset={0}>{crossText}</textPath>
              </text>
              <text className="text-loop-text" style={textStyle} {...paint(crossFill)} dominantBaseline="central" aria-hidden="true" textLength={metrics.crossLength || undefined} lengthAdjust="spacing">
                <textPath ref={crossTailRef} href={`#${crossId}`} startOffset={0}>{crossText}</textPath>
              </text>
            </g>
          )}
          <g transform={mainTransform}>
            <path ref={pathRef} id={pathId} d={d} fill="none" stroke={ribbon ? ribbonColor : 'none'} strokeWidth={ribbon ? ribbonWidth : 0} strokeLinecap="round" />
            <text className="text-loop-text" style={textStyle} {...paint(fill)} dominantBaseline="central" aria-hidden="true" textLength={metrics.length || undefined} lengthAdjust="spacing">
              <textPath ref={headRef} href={`#${pathId}`} startOffset={0}>{loopText}</textPath>
            </text>
            <text className="text-loop-text" style={textStyle} {...paint(fill)} dominantBaseline="central" aria-hidden="true" textLength={metrics.length || undefined} lengthAdjust="spacing">
              <textPath ref={tailRef} href={`#${pathId}`} startOffset={0}>{loopText}</textPath>
            </text>
          </g>
        </g>
      </svg>
    </div>
  );
};

export default TextLoop;
