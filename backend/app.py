"""FastAPI application entrypoint for HealSync AI."""

from __future__ import annotations

import hashlib
import threading
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import CORS_ORIGINS, DB_PATH, get_integration_status
from .routers import admin, ai_ops, auth, continuity, doctors, email_governance, feedback, labs, patients, pharmacy, pulse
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
