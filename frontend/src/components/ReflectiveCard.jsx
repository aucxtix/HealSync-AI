'use client';

import { memo, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { HugeiconsIcon } from '@hugeicons/react';
import { CheckmarkBadge01Icon, FingerPrintIcon } from '@hugeicons/core-free-icons';

import './ReflectiveCard.css';

const THEMES = {
  dark: {
    '--rc-base': '#12221e',
    '--rc-shadow': '0 22px 44px -20px rgba(0, 0, 0, 0.8), 0 6px 16px -8px rgba(0, 0, 0, 0.5)',
    '--rc-ink': '#f0f3ee',
    '--rc-muted': 'rgba(240, 243, 238, 0.68)',
    '--rc-tile': 'linear-gradient(180deg, #1d5147 0%, #123b35 100%)',
    '--rc-tile-edge': 'rgba(126, 194, 177, 0.2)',
    '--rc-tile-highlight': 'rgba(240, 243, 238, 0.14)',
    '--rc-tile-shadow': '0 4px 10px -4px rgba(0, 0, 0, 0.7)',
    '--rc-rim': 'rgba(126, 194, 177, 0.16)',
    '--rc-rim-highlight': 'rgba(240, 243, 238, 0.12)'
  },
  light: {
    '--rc-base': '#edefe8',
    '--rc-shadow': '0 22px 44px -22px rgba(18, 59, 53, 0.28), 0 6px 16px -10px rgba(18, 59, 53, 0.16)',
    '--rc-ink': '#123b35',
    '--rc-muted': 'rgba(32, 42, 39, 0.66)',
    '--rc-tile': 'linear-gradient(180deg, #ffffff 0%, #f0f3ee 100%)',
    '--rc-tile-edge': 'rgba(18, 59, 53, 0.12)',
    '--rc-tile-highlight': 'rgba(255, 255, 255, 1)',
    '--rc-tile-shadow': '0 4px 10px -5px rgba(18, 59, 53, 0.25)',
    '--rc-rim': 'rgba(18, 59, 53, 0.1)',
    '--rc-rim-highlight': 'rgba(255, 255, 255, 0.8)'
  }
};

const VIEW_DISTANCE = 900;
const OVERSCAN = 1.2;
const INTRO_MS = 1400;

const VERTEX = `#version 300 es
in vec2 aPosition;
out vec2 vUv;
void main() {
  vUv = aPosition * 0.5 + 0.5;
  gl_Position = vec4(aPosition, 0.0, 1.0);
}`;

const PLATE = `#version 300 es
precision highp float;
in vec2 vUv;
out vec4 fragColor;

uniform vec2 uSize;
uniform float uRadius;
uniform float uScale;
uniform mat3 uRotate;
uniform float uBlur;
uniform float uRough;
uniform float uMetal;
uniform vec3 uTint;
uniform float uWarp;
uniform float uWarpScale;
uniform float uShine;
uniform float uBevel;
uniform float uGlare;
uniform vec2 uPointer;
uniform float uTheme;

const float VIEW = ${VIEW_DISTANCE.toFixed(1)};

float hash(vec2 p) {
  vec3 p3 = fract(vec3(p.xyx) * 0.1031);
  p3 += dot(p3, p3.yzx + 33.33);
  return fract((p3.x + p3.y) * p3.z);
}

vec2 hash2(vec2 p) {
  vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.103, 0.0973));
  p3 += dot(p3, p3.yzx + 33.33);
  return fract((p3.xx + p3.yz) * p3.zy) * 2.0 - 1.0;
}

vec3 gradientNoise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
  vec2 du = 30.0 * f * f * (f * (f - 2.0) + 1.0);
  vec2 ga = hash2(i);
  vec2 gb = hash2(i + vec2(1.0, 0.0));
  vec2 gc = hash2(i + vec2(0.0, 1.0));
  vec2 gd = hash2(i + vec2(1.0, 1.0));
  float va = dot(ga, f);
  float vb = dot(gb, f - vec2(1.0, 0.0));
  float vc = dot(gc, f - vec2(0.0, 1.0));
  float vd = dot(gd, f - vec2(1.0, 1.0));
  float k = va - vb - vc + vd;
  float value = va + u.x * (vb - va) + u.y * (vc - va) + u.x * u.y * k;
  vec2 slope = ga + u.x * (gb - ga) + u.y * (gc - ga) + u.x * u.y * (ga - gb - gc + gd) + du * (u.yx * k + vec2(vb, vc) - va);
  return vec3(value, slope);
}

float valueNoise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), u.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x), u.y);
}

float erf(float x) {
  float x2 = x * x;
  return sign(x) * sqrt(1.0 - exp(-x2 * (1.2732395 + 0.147 * x2) / (1.0 + 0.147 * x2)));
}

float band(float x, float halfWidth, float sigma) {
  float s = 1.4142136 * max(sigma, 0.0001);
  return 0.5 * (erf((x + halfWidth) / s) - erf((x - halfWidth) / s));
}

float strip(vec2 q, vec2 center, vec2 dir, float halfWidth, vec2 sigma) {
  vec2 normal = vec2(-dir.y, dir.x);
  return band(dot(q - center, normal), halfWidth, length(sigma * normal));
}

const vec2 SWEEP = vec2(0.5, 0.86);

float softbox(vec2 q, vec2 sigma) {
  float key = strip(q, vec2(-0.1, -0.16), normalize(SWEEP), 0.022, sigma + 0.018);
  float top = band(q.y + 0.6, 0.12, sigma.y + 0.05);
  float side = band(q.x - 0.46, 0.05, sigma.x + 0.05);
  return key + top * 0.8 + side * 0.35;
}

float room(vec2 q, vec2 sigma) {
  float fall = smoothstep(-0.55, 0.5, q.y);
  float flag = strip(q, vec2(0.24, -0.02), normalize(SWEEP), 0.09, sigma + 0.08);
  return mix(0.85, 0.12, fall) * (1.0 - 0.6 * flag);
}

void main() {
  vec2 p = vec2(vUv.x - 0.5, 0.5 - vUv.y) * uSize;
  vec2 halfSize = uSize * 0.5;
  float r = min(uRadius, min(halfSize.x, halfSize.y));
  vec2 corner = abs(p) - halfSize + r;
  vec2 side = vec2(p.x >= 0.0 ? 1.0 : -1.0, p.y >= 0.0 ? 1.0 : -1.0);
  float d;
  vec2 outward;
  if (corner.x > 0.0 && corner.y > 0.0) {
    d = length(corner) - r;
    outward = normalize(corner) * side;
  } else if (corner.x > corner.y) {
    d = corner.x - r;
    outward = vec2(side.x, 0.0);
  } else {
    d = corner.y - r;
    outward = vec2(0.0, side.y);
  }
  float coverage = clamp(0.5 - d * uScale, 0.0, 1.0);

  float chamferWidth = min(uBevel, max(r, 1.0));
  float chamfer = chamferWidth > 0.01 ? 1.0 - smoothstep(0.0, chamferWidth, -d) : 0.0;
  vec2 slope = outward * chamfer;

  vec2 wp = p / (220.0 * uWarpScale);
  vec3 w1 = gradientNoise(wp);
  vec3 w2 = gradientNoise(wp * 2.07 + 13.7);
  vec2 ripple = (w1.yz + w2.yz * 0.5) * uWarp;
  slope += ripple * 0.008;

  float grain = valueNoise(vec2(p.x * 0.008, p.y * 0.55)) * 0.45 + valueNoise(vec2(p.x * 0.019 + 3.7, p.y * 0.23)) * 0.35 + valueNoise(vec2(p.x * 0.004 + 9.2, p.y * 0.09)) * 0.2;
  float brush = uRough * uRough;
  slope.y += (grain - 0.5) * brush * 0.004;

  vec3 normal = uRotate * normalize(vec3(slope, 1.0));
  vec3 position = uRotate * vec3(p, 0.0);
  vec3 view = normalize(position - vec3(0.0, 0.0, VIEW));
  vec3 bounce = reflect(view, normal);
  vec2 q = bounce.xy / max(bounce.z, 0.2);

  vec2 footprint = fwidth(q);
  vec2 sigma = sqrt(vec2(uBlur / VIEW) * vec2(uBlur / VIEW) + footprint * footprint * 0.5);
  sigma += vec2(0.004, 0.05) * uRough;

  vec3 scene = vec3(room(q, sigma));
  scene *= 1.0 + (grain - 0.5) * brush * 0.3;

  vec2 toPointer = (uPointer - p) / (120.0 + uBlur * 4.0);
  vec2 spread = toPointer * vec2(1.0, 1.0 / (1.0 + 2.5 * uRough));
  float reach = dot(spread, spread);
  float glint = max(1.0 + 3.0 * dot(slope, toPointer), 0.0);
  float glare = (exp(-reach * 1.6) + exp(-reach * 0.35) * 0.15) * glint * uGlare * (1.0 + 0.8 * (grain - 0.5) * brush);
  float highlight = (softbox(q, sigma) * uShine + glare) * mix(0.4, 1.0, uMetal);

  vec3 dark = vec3(0.008, 0.022, 0.018) + uTint * (scene * 0.12 * uMetal + highlight * 0.38);
  vec3 light = uTint * (vec3(0.84, 0.86, 0.84) * (1.0 - 0.45 * uMetal * (1.0 - clamp(scene, 0.0, 1.0))) + highlight * 0.35);
  vec3 color = mix(dark, light, uTheme);
  color = min(color, 0.72) + 0.28 * (1.0 - exp(-max(color - 0.72, 0.0) / 0.28));
  color = pow(clamp(color, 0.0, 1.0), vec3(1.0 / 2.2));

  color += (hash(gl_FragCoord.xy) - 0.5) / 255.0;
  color = clamp(color, 0.0, 1.0);
  fragColor = vec4(color * coverage, coverage);
}`;

const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
const toPx = value => (typeof value === 'number' ? `${value}px` : value);

const parseColor = value => {
  const text = String(value || '').trim();
  const hex = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(text);
  if (hex) {
    const full = hex[1].length === 3 ? hex[1].replace(/./g, d => d + d) : hex[1];
    return [0, 2, 4].map(i => parseInt(full.slice(i, i + 2), 16) / 255);
  }
  return [1, 1, 1];
};

const compile = (gl, type, source) => {
  const shader = gl.createShader(type);
  if (!shader) return null;
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    gl.deleteShader(shader);
    return null;
  }
  return shader;
};

const link = (gl, fragmentSource) => {
  const vertex = compile(gl, gl.VERTEX_SHADER, VERTEX);
  const fragment = compile(gl, gl.FRAGMENT_SHADER, fragmentSource);
  const program = vertex && fragment ? gl.createProgram() : null;
  if (!vertex || !fragment || !program) return null;
  gl.attachShader(program, vertex);
  gl.attachShader(program, fragment);
  gl.bindAttribLocation(program, 0, 'aPosition');
  gl.linkProgram(program);
  gl.deleteShader(vertex);
  gl.deleteShader(fragment);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    gl.deleteProgram(program);
    return null;
  }
  const uniforms = {};
  const count = gl.getProgramParameter(program, gl.ACTIVE_UNIFORMS);
  for (let i = 0; i < count; i++) {
    const info = gl.getActiveUniform(program, i);
    if (info) uniforms[info.name] = gl.getUniformLocation(program, info.name);
  }
  return { program, uniforms };
};

const ReflectiveCard = ({
  name = 'Aarav Sharma',
  role = 'Patient Continuity ID',
  badge = 'Verified',
  status = 'Active',
  statusColor = '#38866b',
  idLabel = 'Passport ID',
  idValue = 'HS-P001-2026',
  children,
  theme = 'dark',
  tint = '#4c8a7b',
  metalness = 1,
  roughness = 0.28,
  blurStrength = 6,
  warp = 0.55,
  warpScale = 1,
  shine = 1.05,
  bevel = 3,
  glare = 0.55,
  enableTilt = true,
  tiltStrength = 10,
  intro = true,
  width = 300,
  height = 380,
  radius = 22,
  className = '',
  style
}) => {
  const rootRef = useRef(null);
  const bodyRef = useRef(null);
  const canvasRef = useRef(null);
  const wakeRef = useRef(null);
  const [generation, setGeneration] = useState(0);

  const palette = theme === 'light' ? 'light' : 'dark';
  const settingsRef = useRef({});
  settingsRef.current = {
    tint: parseColor(tint).map(c => Math.pow(c, 2.2)),
    metalness: clamp(metalness, 0, 1),
    roughness: clamp(roughness, 0, 1),
    blurStrength: clamp(blurStrength, 0, 40),
    warp: clamp(warp, 0, 2),
    warpScale: clamp(warpScale, 0.2, 4),
    shine: clamp(shine, 0, 3),
    bevel: clamp(bevel, 0, 16),
    glare: clamp(glare, 0, 1),
    enableTilt,
    tiltStrength: clamp(tiltStrength, 0, 30),
    radius: Math.max(0, radius),
    theme: palette === 'light' ? 1 : 0,
    intro
  };

  useEffect(() => {
    wakeRef.current?.();
  });

  useLayoutEffect(() => {
    const root = rootRef.current;
    if (!root || !settingsRef.current.intro) return;
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    root.style.setProperty('--rc-presence', '0');
    root.style.setProperty('--rc-lift', '14px');
  }, []);

  useEffect(() => {
    const root = rootRef.current;
    const body = bodyRef.current;
    const canvas = canvasRef.current;
    if (!root || !body || !canvas) return;

    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const gl = canvas.getContext('webgl2', { alpha: true, premultipliedAlpha: true, antialias: false, depth: false, stencil: false });
    const plate = gl ? link(gl, PLATE) : null;
    let vao = null;
    let buf = null;
    const rotation = new Float32Array(9);

    if (gl && plate) {
      vao = gl.createVertexArray();
      gl.bindVertexArray(vao);
      buf = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
      gl.enableVertexAttribArray(0);
      gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
      gl.disable(gl.BLEND);
      gl.disable(gl.DEPTH_TEST);
    }

    const x = { p: 0, v: 0, target: 0 };
    const y = { p: 0, v: 0, target: 0 };
    const light = { p: 0, target: 0 };
    const pointer = { x: 0, y: 0 };
    const size = { width: body.offsetWidth, height: body.offsetHeight, scale: 1 };
    let presence = 1;
    let presenceStart = 0;
    let slowUntil = 0;
    let raf = 0;
    let last = 0;
    let visible = true;

    const applyResize = () => {
      size.width = Math.max(1, body.offsetWidth);
      size.height = Math.max(1, body.offsetHeight);
      size.scale = Math.min(window.devicePixelRatio || 1, 2);
      const w = Math.max(1, Math.round(size.width * size.scale));
      const h = Math.max(1, Math.round(size.height * size.scale));
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
      }
    };

    const write = () => {
      const s = settingsRef.current;
      const angle = s.enableTilt && !reduced ? s.tiltStrength : 0;
      root.style.setProperty('--rc-rotate-x', `${(y.p * angle).toFixed(3)}deg`);
      root.style.setProperty('--rc-rotate-y', `${(-x.p * angle).toFixed(3)}deg`);
      const eased = 1 - Math.pow(1 - presence, 3);
      root.style.setProperty('--rc-presence', eased.toFixed(4));
      root.style.setProperty('--rc-lift', `${((1 - eased) * 14).toFixed(2)}px`);
    };

    const frame = now => {
      raf = 0;
      const dt = Math.min(0.05, (now - last) / 1000 || 0);
      last = now;
      const slow = now < slowUntil;
      const stiffness = slow ? 24 : 120;
      const damping = slow ? 9 : 16;
      for (const axis of [x, y]) {
        axis.v += (stiffness * (axis.target - axis.p) - damping * axis.v) * dt;
        axis.p += axis.v * dt;
      }
      const tau = light.target > light.p ? 0.18 : slow ? 0.9 : 0.45;
      light.p += (light.target - light.p) * (1 - Math.exp(-dt / tau));
      if (presence < 1) presence = clamp((now - presenceStart) / 650, 0, 1);

      const moving =
        Math.abs(x.target - x.p) > 0.0005 ||
        Math.abs(y.target - y.p) > 0.0005 ||
        Math.abs(x.v) > 0.0005 ||
        Math.abs(y.v) > 0.0005 ||
        Math.abs(light.target - light.p) > 0.002 ||
        presence < 1;

      if (!moving) {
        x.p = x.target;
        y.p = y.target;
        x.v = 0;
        y.v = 0;
        light.p = light.target;
      }
      write();

      if (gl && plate) {
        const s = settingsRef.current;
        const angle = (s.enableTilt && !reduced ? s.tiltStrength : 0) * (Math.PI / 180);
        const rx = y.p * angle;
        const ry = -x.p * angle;
        const cx = Math.cos(rx), sx = Math.sin(rx), cy = Math.cos(ry), sy = Math.sin(ry);
        rotation.set([cy, sx * sy, -cx * sy, 0, cx, sx, sy, -sx * cy, cx * cy]);

        gl.bindFramebuffer(gl.FRAMEBUFFER, null);
        gl.viewport(0, 0, canvas.width, canvas.height);
        gl.useProgram(plate.program);
        const u = plate.uniforms;
        gl.uniform2f(u.uSize, size.width, size.height);
        gl.uniform1f(u.uRadius, s.radius);
        gl.uniform1f(u.uScale, canvas.width / Math.max(1, size.width));
        gl.uniformMatrix3fv(u.uRotate, false, rotation);
        gl.uniform1f(u.uBlur, s.blurStrength);
        gl.uniform1f(u.uRough, s.roughness);
        gl.uniform1f(u.uMetal, s.metalness);
        gl.uniform3fv(u.uTint, s.tint);
        gl.uniform1f(u.uWarp, s.warp);
        gl.uniform1f(u.uWarpScale, s.warpScale);
        gl.uniform1f(u.uShine, s.shine);
        gl.uniform1f(u.uBevel, s.bevel);
        gl.uniform1f(u.uGlare, s.glare * light.p);
        gl.uniform2f(u.uPointer, pointer.x, pointer.y);
        gl.uniform1f(u.uTheme, s.theme);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
      }

      if (moving && visible) raf = requestAnimationFrame(frame);
    };

    const wake = () => {
      if (raf || !visible) return;
      last = performance.now();
      raf = requestAnimationFrame(frame);
    };
    wakeRef.current = wake;

    const aimAt = e => {
      const rect = root.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const nx = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      const ny = ((e.clientY - rect.top) / rect.height) * 2 - 1;
      pointer.x = nx * size.width * 0.5;
      pointer.y = ny * size.height * 0.5;
      x.target = clamp(nx, -1, 1);
      y.target = clamp(ny, -1, 1);
      light.target = 1;
      slowUntil = 0;
      wake();
    };
    const release = () => {
      x.target = 0;
      y.target = 0;
      light.target = 0;
      wake();
    };

    root.addEventListener('pointerenter', aimAt);
    root.addEventListener('pointermove', aimAt);
    root.addEventListener('pointerleave', release);

    const onRestored = () => setGeneration(v => v + 1);
    canvas.addEventListener('webglcontextrestored', onRestored);

    const ro = new ResizeObserver(() => {
      applyResize();
      wake();
    });
    ro.observe(body);

    const io = new IntersectionObserver(entries => {
      visible = entries.some(e => e.isIntersecting);
      wake();
    });
    io.observe(root);

    applyResize();
    if (settingsRef.current.intro && !reduced && generation === 0) {
      x.p = 0.55;
      y.p = -0.45;
      light.p = 1;
      presence = 0;
      presenceStart = performance.now();
      slowUntil = performance.now() + INTRO_MS;
    }
    write();
    wake();

    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      io.disconnect();
      root.removeEventListener('pointerenter', aimAt);
      root.removeEventListener('pointermove', aimAt);
      root.removeEventListener('pointerleave', release);
      canvas.removeEventListener('webglcontextrestored', onRestored);
      if (gl && !gl.isContextLost()) {
        if (buf) gl.deleteBuffer(buf);
        if (vao) gl.deleteVertexArray(vao);
        if (plate) gl.deleteProgram(plate.program);
      }
    };
  }, [generation]);

  const corner = Math.max(0, radius);
  const cardStyle = {
    ...THEMES[palette],
    '--rc-width': toPx(width),
    '--rc-height': toPx(height),
    '--rc-radius': `${corner}px`,
    '--rc-pad': `${Math.round(clamp(corner * 0.8, 16, 22))}px`,
    '--rc-tile-radius': `${Math.round(clamp(corner * 0.5, 8, 14))}px`,
    '--rc-status': statusColor
  };

  return (
    <div ref={rootRef} className={`reflective-card ${className}`.trim()} style={{ ...cardStyle, ...style }}>
      <div ref={bodyRef} className="reflective-card__body">
        <canvas ref={canvasRef} className="reflective-card__canvas" aria-hidden="true" />
        <div className="reflective-card__content">
          {children ?? (
            <>
              {(badge || status) && (
                <div className="reflective-card__header">
                  {badge && (
                    <span className="reflective-card__badge">
                      <HugeiconsIcon icon={CheckmarkBadge01Icon} size={16} strokeWidth={1.8} />
                      {badge}
                    </span>
                  )}
                  {status && (
                    <span className="reflective-card__status">
                      <span className="reflective-card__dot" />
                      {status}
                    </span>
                  )}
                </div>
              )}
              <div className="reflective-card__identity">
                {name && <h3 className="reflective-card__name">{name}</h3>}
                {role && <p className="reflective-card__role">{role}</p>}
              </div>
              {(idLabel || idValue) && (
                <div className="reflective-card__footer">
                  <div className="reflective-card__id">
                    {idLabel && <span className="reflective-card__label">{idLabel}</span>}
                    {idValue && <span className="reflective-card__value">{idValue}</span>}
                  </div>
                  <span className="reflective-card__tile">
                    <HugeiconsIcon icon={FingerPrintIcon} size={22} strokeWidth={1.6} />
                  </span>
                </div>
              )}
            </>
          )}
        </div>
        <span className="reflective-card__rim" />
      </div>
    </div>
  );
};

export default memo(ReflectiveCard);
