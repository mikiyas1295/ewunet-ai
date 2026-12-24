import type { Analysis, Page, Stats, User } from "@/types/api";

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string, public fields?: string[]) { super(message); }
}
let csrf: string | null = null;
export const setCsrf = (t: string | null) => { csrf = t; };

async function req<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const method = (init.method || "GET").toUpperCase();
  if (method !== "GET") {
    if (!csrf) { try { csrf = (await raw<{ csrf_token: string }>("/auth/csrf")).csrf_token; } catch { /* not signed in */ } }
    if (csrf) headers.set("X-CSRF-Token", csrf);
  }
  return raw<T>(path, { ...init, headers });
}
async function raw<T>(path: string, init: RequestInit = {}): Promise<T> {
  const r = await fetch(`/api/v1${path}`, { credentials: "include", ...init });
  if (r.status === 204) return undefined as T;
  const ct = r.headers.get("content-type") || "";
  if (r.status === 401 && typeof window !== "undefined" && !/^\/(auth\/|users\/me$|public\/)/.test(path)) {
    window.location.assign("/login"); // session expired mid-use
  }
  if (!r.ok) {
    const e = ct.includes("json") ? (await r.json()).error : null;
    throw new ApiError(r.status, e?.code || "error", e?.message || "Request failed.", e?.fields);
  }
  return (ct.includes("json") ? r.json() : r.blob()) as Promise<T>;
}
const json = (method: string, body: unknown): RequestInit => ({ method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const api = {
  register: (b: { email: string; password: string; full_name: string; locale: string }) => req<{ message: string }>("/auth/register", json("POST", b)),
  /** Returns {user} when signed in, or {mfaToken} when a second factor is still needed. */
  login: async (email: string, password: string): Promise<{ user: User } | { mfaToken: string }> => {
    const r = await req<any>("/auth/login", json("POST", { email, password }));
    if (r.mfa_required) return { mfaToken: r.mfa_token as string };
    csrf = r.csrf_token; return { user: r.user as User };
  },
  loginMfa: async (mfa_token: string, code: string) => { const r = await req<{ user: User; csrf_token: string }>("/auth/login/mfa", json("POST", { mfa_token, code })); csrf = r.csrf_token; return r.user; },
  mfaSetup: (password: string) => req<{ secret: string; otpauth_uri: string }>("/users/me/mfa/setup", json("POST", { password })),
  mfaEnable: (code: string) => req<{ recovery_codes: string[] }>("/users/me/mfa/enable", json("POST", { code })),
  mfaDisable: (password: string, code: string) => req<void>("/users/me/mfa/disable", json("POST", { password, code })),
  logout: async () => { await req("/auth/logout", { method: "POST" }); csrf = null; },
  forgot: (email: string) => req<{ message: string }>("/auth/forgot-password", json("POST", { email })),
  reset: (token: string, password: string) => req<void>("/auth/reset-password", json("POST", { token, password })),
  verifyEmail: (token: string) => req<void>("/auth/verify-email", json("POST", { token })),
  me: () => req<User>("/users/me"),
  patchMe: (b: Partial<Pick<User, "full_name" | "locale">>) => req<User>("/users/me", json("PATCH", b)),
  changePassword: (current_password: string, new_password: string) => req<void>("/users/me/password", json("PUT", { current_password, new_password })),
  deleteMe: async (password: string) => { await req("/users/me", json("DELETE", { password })); csrf = null; },
  prefs: () => req<{ notify_email: boolean; retention_days: number }>("/users/me/preferences"),
  savePrefs: (b: { notify_email: boolean; retention_days: number }) => req("/users/me/preferences", json("PUT", b)),
  stats: () => req<Stats>("/users/me/stats"),
  uploadImage: (file: File) => { const f = new FormData(); f.append("file", file); return req<Analysis>("/deepfake/image", { method: "POST", body: f }); },
  uploadVideo: (file: File) => { const f = new FormData(); f.append("file", file); return req<Analysis>("/deepfake/video", { method: "POST", body: f }); },
  uploadReceipt: (file: File, provider: "cbe" | "telebirr") => { const f = new FormData(); f.append("provider", provider); f.append("file", file); return req<Analysis>("/receipts/analyze", { method: "POST", body: f }); },
  analysis: (id: string) => req<Analysis>(`/analyses/${id}`),
  analyses: (p: Record<string, string | number | undefined>) => {
    const q = new URLSearchParams(); Object.entries(p).forEach(([k, v]) => v !== undefined && v !== "" && q.set(k, String(v)));
    return req<Page<Analysis>>(`/analyses?${q}`);
  },
  deleteAnalysis: (id: string) => req<void>(`/analyses/${id}`, { method: "DELETE" }),
  report: (id: string) => req<Blob>(`/analyses/${id}/report`),
  share: (id: string, expires_hours: number) => req<{ url: string; expires_at: string }>(`/analyses/${id}/share`, json("POST", { expires_hours })),
  unshare: (id: string) => req<void>(`/analyses/${id}/share`, { method: "DELETE" }),
  feedback: (id: string, says_incorrect: boolean, comment: string) => req<void>(`/analyses/${id}/feedback`, json("POST", { says_incorrect, comment })),
  publicReport: (token: string) => req<any>(`/public/reports/${encodeURIComponent(token)}`),
  admin: {
    dashboard: () => req<any>("/admin/dashboard"), health: () => req<any>("/admin/system-health"), rateLimits: () => req<any>("/admin/rate-limits"),
    failures: () => req<any>("/admin/failures"), logs: (page: number) => req<any>(`/admin/logs?page=${page}`),
    users: (q: string, page: number) => req<any>(`/admin/users?${new URLSearchParams({ q, page: String(page) })}`),
    patchUser: (id: string, b: { is_active?: boolean; role?: string }) => req<any>(`/admin/users/${id}`, json("PATCH", b)),
  },
};
