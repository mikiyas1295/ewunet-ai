"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useEffect, useState } from "react";
import { useAuth, useRequireAuth } from "@/lib/auth";
import { useT } from "@/lib/i18n";
import { api } from "@/lib/api";

function Logo() {
  return <span aria-hidden className="grid h-9 w-9 place-items-center rounded-xl bg-brand text-white shadow-lg"><svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><path d="M12 3l7 3v5c0 5-3 8.5-7 10-4-1.5-7-5-7-10V6z"/><path d="M9 12l2 2 4-4"/></svg></span>;
}
const ICONS: Record<string, string> = {
  "/dashboard": "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z",
  "/deepfake": "M4 8V5h3M17 5h3v3M20 16v3h-3M7 19H4v-3M9 10h.01M15 10h.01M9 15c2 1.5 4 1.5 6 0",
  "/receipts": "M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6",
  "/history": "M12 7v5l3 2M4 12a8 8 0 1 0 3-6M4 4v4h4",
  "/settings": "M4 7h10M18 7h2M4 17h4M12 17h8M16 5v4M10 15v4",
  "/admin": "M12 3l7 3v5c0 5-3 8.5-7 10-4-1.5-7-5-7-10V6z",
};

export function ThemeLang() {
  const { locale, setLocale, t } = useT(); const { user } = useAuth();
  const [dark, setDark] = useState(false);
  useEffect(() => { const d = localStorage.getItem("theme") ? localStorage.getItem("theme") === "dark" : matchMedia("(prefers-color-scheme: dark)").matches; setDark(d); document.documentElement.classList.toggle("dark", d); }, []);
  const toggle = () => { const d = !dark; setDark(d); localStorage.setItem("theme", d ? "dark" : "light"); document.documentElement.classList.toggle("dark", d); };
  const lang = (l: "en" | "am") => { setLocale(l); if (user) api.patchMe({ locale: l }).catch(() => {}); };
  return <div className="flex items-center gap-2">
    <button className="btn-ghost px-2 py-1" onClick={toggle} aria-label={t("theme")}>{dark ? "☀" : "☾"}</button>
    <select aria-label={t("language")} className="input w-auto py-1" value={locale} onChange={(e) => lang(e.target.value as "en" | "am")}><option value="en">English</option><option value="am">አማርኛ</option></select>
  </div>;
}

export function PublicNav() {
  const { t } = useT(); const { user } = useAuth();
  return <header className="sticky top-0 z-40 border-b border-line bg-surface/80 backdrop-blur"><div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-3">
    <Link href="/" className="flex items-center gap-2.5 text-lg font-bold"><Logo />{t("app")}</Link>
    <nav className="flex items-center gap-3 text-sm"><Link href="/about" className="hidden sm:block">About</Link>
      <ThemeLang />
      {user ? <Link className="btn-primary" href="/dashboard">{t("dashboard")}</Link> : <><Link href="/login" className="btn-ghost">{t("signIn")}</Link><Link href="/register" className="btn-primary">{t("signUp")}</Link></>}
    </nav></div></header>;
}

export function PublicFooter() {
  return <footer className="mt-16 border-t border-line py-8 text-sm text-mute"><div className="mx-auto flex max-w-6xl flex-wrap justify-between gap-4 px-4">
    <p>© Ewunet AI</p><nav className="flex gap-4"><Link href="/about">About</Link><Link href="/contact">Contact</Link><Link href="/privacy">Privacy</Link><Link href="/terms">Terms</Link></nav></div></footer>;
}

export function AppShell({ children, admin = false }: { children: ReactNode; admin?: boolean }) {
  const { user, loading, signOut } = useRequireAuth(admin); const { t } = useT(); const path = usePathname(); const r = useRouter();
  if (loading || !user || (admin && user.role !== "admin")) return <p className="p-8 text-mute">Loading…</p>;
  const links = [["/dashboard", t("dashboard")], ["/deepfake", t("deepfake")], ["/receipts", t("receipts")], ["/history", t("history")], ["/settings", t("settings")], ...(user.role === "admin" ? [["/admin", t("admin")]] : [])];
  return <div className="min-h-screen md:flex">
    <aside className="border-b border-line bg-surface md:sticky md:top-0 md:h-screen md:w-64 md:border-b-0 md:border-r">
      <div className="flex items-center justify-between p-4"><Link href="/dashboard" className="flex items-center gap-2.5 text-lg font-bold"><Logo />{t("app")}</Link></div>
      <nav aria-label="Main" className="flex gap-1 overflow-x-auto px-3 pb-3 md:flex-col">
        {links.map(([h, l]) => <Link key={h} href={h} aria-current={path.startsWith(h) ? "page" : undefined} className={`flex items-center gap-3 whitespace-nowrap rounded-xl px-3.5 py-2.5 text-sm transition ${path.startsWith(h) ? "bg-brand/10 font-semibold text-brand" : "text-mute hover:bg-line/50 hover:text-ink"}`}><svg aria-hidden viewBox="0 0 24 24" className="h-5 w-5 shrink-0" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={ICONS[h]} /></svg>{l}</Link>)}
      </nav></aside>
    <div className="min-w-0 flex-1"><div className="sticky top-0 z-30 flex flex-wrap items-center justify-end gap-3 border-b border-line bg-surface/80 px-4 py-2.5 backdrop-blur"><ThemeLang /><span className="hidden text-sm text-mute sm:block">{user.email}</span>
      <button className="btn-ghost" onClick={async () => { await signOut(); r.push("/"); }}>{t("signOut")}</button></div>
      <main className="mx-auto max-w-6xl p-4 md:p-8">{children}</main></div></div>;
}
