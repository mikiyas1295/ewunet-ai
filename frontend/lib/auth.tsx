"use client";
import { createContext, useCallback, useContext, useEffect, useState, ReactNode } from "react";
import { useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import type { User } from "@/types/api";

const Ctx = createContext<{ user: User | null; loading: boolean; refresh: () => Promise<void>; signIn: (e: string, p: string) => Promise<string | null>; signInMfa: (token: string, code: string) => Promise<void>; signOut: () => Promise<void> }>(null as any);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const refresh = useCallback(async () => {
    try { setUser(await api.me()); } catch (e) { if (!(e instanceof ApiError && e.status === 401)) console.error(e); setUser(null); }
    setLoading(false);
  }, []);
  useEffect(() => { refresh(); }, [refresh]);
  return <Ctx.Provider value={{
    user, loading, refresh,
    signIn: async (e, p) => { const r = await api.login(e, p); if ("mfaToken" in r) return r.mfaToken; setUser(r.user); return null; },
    signInMfa: async (tok, code) => { setUser(await api.loginMfa(tok, code)); },
    signOut: async () => { try { await api.logout(); } finally { setUser(null); } },
  }}>{children}</Ctx.Provider>;
}
export const useAuth = () => useContext(Ctx);

/** Client-side route guard. The server still enforces auth on every endpoint. */
export function useRequireAuth(admin = false) {
  const a = useAuth(); const r = useRouter();
  useEffect(() => {
    if (a.loading) return;
    if (!a.user) r.replace("/login");
    else if (admin && a.user.role !== "admin") r.replace("/dashboard");
  }, [a.loading, a.user, admin, r]);
  return a;
}
