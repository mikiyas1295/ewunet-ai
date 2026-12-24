"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { PublicNav } from "@/components/Shell";
import { Field, errText } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { useT } from "@/lib/i18n";

export default function Login() {
  const { t } = useT(); const { signIn, signInMfa } = useAuth(); const r = useRouter();
  const [email, setEmail] = useState(""); const [pw, setPw] = useState(""); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  const [mfaToken, setMfaToken] = useState<string | null>(null); const [code, setCode] = useState("");
  const run = async (fn: () => Promise<void>) => { setBusy(true); setErr(""); try { await fn(); } catch (x) { setErr(errText(x)); } setBusy(false); };
  return <><PublicNav /><main className="mx-auto max-w-sm px-4 py-12"><h1 className="text-2xl font-semibold">{t("signIn")}</h1>
    {mfaToken === null ? <form className="mt-6 space-y-4" onSubmit={(e) => { e.preventDefault(); run(async () => { const tok = await signIn(email, pw); if (tok) setMfaToken(tok); else r.push("/dashboard"); }); }}>
      <Field label={t("email")}><input className="input" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
      <Field label={t("password")}><input className="input" type="password" required autoComplete="current-password" value={pw} onChange={(e) => setPw(e.target.value)} /></Field>
      {err && <p role="alert" className="text-sm text-bad">{err}</p>}
      <button className="btn-primary w-full" disabled={busy}>{t("signIn")}</button></form>
    : <form className="mt-6 space-y-4" onSubmit={(e) => { e.preventDefault(); run(async () => { await signInMfa(mfaToken, code); r.push("/dashboard"); }); }}>
      <p className="text-sm text-mute">{t("mfaPrompt")}</p>
      <Field label={t("mfaCode")}><input className="input" inputMode="numeric" autoComplete="one-time-code" required autoFocus value={code} onChange={(e) => setCode(e.target.value)} /></Field>
      {err && <p role="alert" className="text-sm text-bad">{err}</p>}
      <button className="btn-primary w-full" disabled={busy}>{t("verify")}</button>
      <button type="button" className="btn-ghost w-full" onClick={() => { setMfaToken(null); setCode(""); setErr(""); }}>{t("backToSignIn")}</button></form>}
    <p className="mt-4 text-sm"><Link href="/forgot-password" className="underline">{t("forgot")}</Link> · <Link href="/register" className="underline">{t("signUp")}</Link></p></main></>;
}
