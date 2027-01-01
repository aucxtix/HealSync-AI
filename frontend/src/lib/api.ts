function resolveApiBase(): string {
  const configured = process.env.NEXT_PUBLIC_API_URL?.trim();
  if (configured && configured !== "/") {
    return configured.replace(/\/$/, "");
  }
  if (typeof window !== "undefined") {
    const host = window.location.hostname;
    if (host === "localhost" || host === "127.0.0.1") {
      return `${window.location.protocol}//${host}:8000`;
    }
    // Same-origin deployment (e.g., Vercel Services rewrites /api/* -> FastAPI backend)
    return "";
  }
  return "http://127.0.0.1:8000";
}

export const API_BASE = resolveApiBase();

const TOKEN_KEY = "healsync_access_token";
const USER_KEY = "healsync_user";

export interface AuthUser {
  user_id: string;
  email: string;
  name: string;
  role: "patient" | "doctor" | "pharmacist" | "lab_tech" | "admin" | "bot";
  linked_entity_id: string;
  status: string;
  phone?: string;
  notification_prefs?: Record<string, boolean>;
  patient?: Record<string, unknown>;
  doctor?: Record<string, unknown>;
  technician?: Record<string, unknown>;
}

export function getToken(): string {
  if (typeof window === "undefined") return "";
  return localStorage.getItem(TOKEN_KEY) || "";
}

export function getStoredUser(): AuthUser | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as AuthUser) : null;
  } catch {
    return null;
  }
}

export function setSession(token: string, user: AuthUser): void {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function roleHome(role: AuthUser["role"]): string {
  switch (role) {
    case "patient":
      return "/patient";
    case "doctor":
      return "/doctor";
    case "pharmacist":
      return "/pharmacy";
    case "lab_tech":
      return "/lab";
    case "admin":
      return "/admin";
    default:
      return "/login";
  }
}

export async function apiFetch<T = unknown>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers = new Headers(options.headers || {});
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${resolveApiBase()}${path}`, {
    ...options,
    headers,
    credentials: "include",
  });

  if (!res.ok) {
    // On expired/invalid session, clear stale localStorage and redirect to /login immediately
    // so no portal ever hangs forever on "Loading ... workspace...".
    if (res.status === 401 && !path.startsWith("/api/auth/login") && !path.startsWith("/api/auth/register")) {
      if (typeof window !== "undefined") {
        clearSession();
        if (window.location.pathname !== "/login") {
          window.location.replace("/login");
        }
      }
    }
    let message = `Request failed (${res.status})`;
    try {
      const err = (await res.json()) as { detail?: string };
      if (err.detail) message = err.detail;
    } catch {
      // ignore parse failure
    }
    throw new Error(message);
  }

  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    return (await res.json()) as T;
  }
  return (await res.text()) as unknown as T;
}
