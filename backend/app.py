"""FastAPI application entrypoint for HealSync AI."""

from __future__ import annotations

import hashlib
import threading
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

from .config import CORS_ORIGINS, DB_PATH, get_integration_status
from .routers import admin, ai_ops, auth, continuity, doctors, email_governance, feedback, labs, patients, pharmacy, pulse, voice_reminders
from .schema import init_platform_db

app = FastAPI(
    title="HealSync AI API",
    description=(
        "End-to-End Continuity of Care Platform wrapping the local `mediconnect/` multi-agent engine "
        "with server-side RBAC, Admin-verified onboarding, patient pharmacy consent, smart reminders, "
        "versioned prescriptions, secure reports, email governance, Sarvam AI voice, and global audit logging."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


_IDEMPOTENCY_LOCK = threading.Lock()
_IN_FLIGHT_MUTATIONS: set[str] = set()
_RECENT_MUTATIONS: dict[str, float] = {}
_COOLDOWN_SECONDS = 3.5


@app.middleware("http")
async def global_double_submit_guard(request: Request, call_next):
    """Prevent duplicate/spam button clicks across ALL accounts and ALL mutating API routes."""
    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and not request.url.path.startswith(
        ("/api/auth/", "/api/health")
    ):
        body = await request.body()
        auth_hdr = request.headers.get("authorization", "")
        sig_raw = f"{auth_hdr}|{request.method}|{request.url.path}|{body.decode('utf-8', errors='ignore')}"
        sig = hashlib.sha256(sig_raw.encode("utf-8")).hexdigest()
        now = time.monotonic()

        with _IDEMPOTENCY_LOCK:
            # Clean expired entries opportunistically
            expired = [k for k, ts in _RECENT_MUTATIONS.items() if now - ts > _COOLDOWN_SECONDS]
            for k in expired:
                _RECENT_MUTATIONS.pop(k, None)

            if sig in _IN_FLIGHT_MUTATIONS or (now - _RECENT_MUTATIONS.get(sig, 0.0)) < _COOLDOWN_SECONDS:
                return JSONResponse(
                    status_code=409,
                    content={"detail": "Request already in progress or just submitted. Please wait a moment."},
                )
            _IN_FLIGHT_MUTATIONS.add(sig)

        try:
            response = await call_next(request)
            with _IDEMPOTENCY_LOCK:
                _IN_FLIGHT_MUTATIONS.discard(sig)
                if 200 <= response.status_code < 400:
                    _RECENT_MUTATIONS[sig] = time.monotonic()
            return response
        except Exception:
            with _IDEMPOTENCY_LOCK:
                _IN_FLIGHT_MUTATIONS.discard(sig)
            raise

    return await call_next(request)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.on_event("startup")
def on_startup() -> None:
    conn = init_platform_db(DB_PATH, seed_demo=True)
    conn.close()


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def api_root_page():
    """Presentable HTML landing card for direct browser visits to port 8000."""
    integrations = get_integration_status()
    frontend_url = CORS_ORIGINS[0] if CORS_ORIGINS else "http://127.0.0.1:3000"
    if "localhost" in frontend_url:
        frontend_url = "http://127.0.0.1:3000"
    badges = "".join(
        f'<div class="chip"><span class="dot {("live" if info.get("mode") in ("live","sqlite","postgresql") else "warn")}"></span>'
        f'<strong>{k.replace("_", " ").title()}</strong>: {info.get("mode", "ok")}</div>'
        for k, info in integrations.items()
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>HealSync AI — Backend API</title>
  <style>
    :root {{ color-scheme: dark; }}
    body {{
      margin: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: #0f141e; color: #f7f4ef; min-height: 100vh;
      display: grid; place-items: center; padding: 24px;
    }}
    .card {{
      max-width: 720px; width: 100%; background: #171e2c;
      border: 1px solid #2b3548; border-radius: 20px; padding: 32px;
      box-shadow: 0 20px 50px rgba(0,0,0,0.4);
    }}
    .pill {{
      display: inline-flex; align-items: center; gap: 8px; font-size: 12px; font-weight: 700;
      text-transform: uppercase; letter-spacing: 0.08em; color: #86e3be;
      background: rgba(46,139,103,0.16); border: 1px solid rgba(46,139,103,0.4);
      padding: 6px 12px; border-radius: 999px;
    }}
    h1 {{ margin: 14px 0 8px; font-size: 28px; letter-spacing: -0.02em; }}
    p {{ margin: 0 0 22px; color: #a9b0be; line-height: 1.55; font-size: 15px; }}
    .actions {{ display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 24px; }}
    a.btn {{
      text-decoration: none; font-size: 13px; font-weight: 700; padding: 10px 18px;
      border-radius: 10px; transition: opacity 150ms ease;
    }}
    a.btn:hover {{ opacity: 0.9; }}
    a.primary {{ background: #2e8b67; color: #ffffff; }}
    a.secondary {{ background: #20293a; color: #f7f4ef; border: 1px solid #2b3548; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(195px, 1fr)); gap: 10px; }}
    .chip {{
      display: flex; align-items: center; gap: 8px; font-size: 12px;
      background: #0f141e; border: 1px solid #2b3548; border-radius: 10px; padding: 9px 12px;
      color: #cbd5e1;
    }}
    .dot {{ width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }}
    .dot.live {{ background: #2e8b67; }}
    .dot.warn {{ background: #e6b43c; }}
  </style>
</head>
<body>
  <main class="card">
    <span class="pill">HealSync AI Backend • Online</span>
    <h1>HealSync AI REST API (Port 8000)</h1>
    <p>
      The FastAPI backend service is running cleanly. Use the HealSync AI web interface for portals and workflows,
      or explore the interactive API documentation below.
    </p>
    <div class="actions">
      <a class="btn primary" href="{frontend_url}">Open HealSync AI Web App (Port 3000)</a>
      <a class="btn secondary" href="/docs">Interactive API Docs (/docs)</a>
      <a class="btn secondary" href="/redoc">ReDoc (/redoc)</a>
      <a class="btn secondary" href="/api/health">JSON Health (/api/health)</a>
    </div>
    <div class="grid">{badges}</div>
  </main>
</body>
</html>"""


@app.get("/api/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "service": "healsync-api",
        "integrations": get_integration_status(),
    }


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error.", "error_type": type(exc).__name__},
    )


app.include_router(auth.router)
app.include_router(patients.router)
app.include_router(doctors.router)
app.include_router(pharmacy.router)
app.include_router(labs.router)
app.include_router(ai_ops.router)
app.include_router(admin.router)
app.include_router(email_governance.router)
app.include_router(pulse.router)
app.include_router(continuity.router)
app.include_router(feedback.router)
app.include_router(voice_reminders.router)
