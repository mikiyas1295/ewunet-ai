"use client";
import Link from "next/link";
import { useState } from "react";
import { PublicNav } from "@/components/Shell";
import { Field, errText } from "@/components/ui";
import { api } from "@/lib/api";
import { useT } from "@/lib/i18n";

export default function Register() {
  const { t, locale } = useT();
  const [f, setF] = useState({ email: "", password: "", full_name: "" }); const [err, setErr] = useState(""); const [done, setDone] = useState(""); const [busy, setBusy] = useState(false);
  const rules = [[t("pwRuleLen"), f.password.length >= 10], [t("pwRuleName"), !f.email || !f.password.toLowerCase().includes(f.email.split("@")[0].toLowerCase())]] as const;
  return <><PublicNav /><main className="mx-auto max-w-sm px-4 py-12"><h1 className="text-2xl font-semibold">{t("signUp")}</h1>
    {done ? <p role="status" className="mt-6 text-sm">{done}</p> :
      <form className="mt-6 space-y-4" onSubmit={async (e) => { e.preventDefault(); setBusy(true); setErr(""); try { setDone((await api.register({ ...f, locale })).message); } catch (x) { setErr(errText(x)); } setBusy(false); }}>
        <Field label={t("fullName")}><input className="input" maxLength={120} autoComplete="name" value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></Field>
        <Field label={t("email")}><input className="input" type="email" required autoComplete="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
        <Field label={t("password")}><input className="input" type="password" required autoComplete="new-password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></Field>
        <ul className="text-xs text-mute">{rules.map(([l, ok]) => <li key={l}>{ok ? "✓" : "•"} {l}</li>)}</ul>
        <p className="text-xs text-mute">{t("pwServerNote")}</p>
        {err && <p role="alert" className="text-sm text-bad">{err}</p>}
        <button className="btn-primary w-full" disabled={busy}>{t("signUp")}</button></form>}
    <p className="mt-4 text-sm"><Link href="/login" className="underline">{t("signIn")}</Link></p></main></>;
}
