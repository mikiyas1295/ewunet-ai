"use client";
import { QRCodeSVG } from "qrcode.react";
import { useState } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useT } from "@/lib/i18n";
import { errText, Field, useToast } from "@/components/ui";

/** Turn two-factor sign-in (authenticator app) on or off. */
export function MfaCard() {
  const { t } = useT(); const { user, refresh } = useAuth(); const toast = useToast();
  const [setup, setSetup] = useState<{ secret: string; otpauth_uri: string } | null>(null);
  const [codes, setCodes] = useState<string[] | null>(null);
  const [f, setF] = useState({ pw: "", code: "" }); const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<void>) => { setBusy(true); try { await fn(); } catch (e) { toast(errText(e), "bad"); } setBusy(false); };

  if (codes) return <div className="card space-y-3"><h2 className="font-medium">{t("mfaRecovery")}</h2>
    <p className="text-sm text-mute">{t("mfaRecoveryNote")}</p>
    <ul className="grid grid-cols-2 gap-1 font-mono text-sm">{codes.map((c) => <li key={c}>{c}</li>)}</ul>
    <button className="btn-primary" onClick={() => { setCodes(null); setF({ pw: "", code: "" }); }}>{t("mfaDone")}</button></div>;

  return <div className="card space-y-3"><h2 className="font-medium">{t("mfaTitle")}</h2>
    <p className="text-sm text-mute">{t("mfaIntro")}</p>
    {user?.mfa_enabled ? <>
      <p className="text-sm font-medium text-ok">{t("mfaOn")}</p><p className="text-xs text-mute">{t("mfaDisableHelp")}</p>
      <Field label={t("currentPassword")}><input className="input" type="password" autoComplete="current-password" value={f.pw} onChange={(e) => setF({ ...f, pw: e.target.value })} /></Field>
      <Field label={t("mfaCode")}><input className="input" autoComplete="one-time-code" value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} /></Field>
      <button className="btn-danger" disabled={busy || !f.pw || !f.code} onClick={() => run(async () => { await api.mfaDisable(f.pw, f.code); await refresh(); setF({ pw: "", code: "" }); toast(t("mfaOffToast")); })}>{t("mfaDisable")}</button></>
    : !setup ? <>
      <p className="text-sm">{t("mfaOff")}</p>
      <Field label={t("currentPassword")}><input className="input" type="password" autoComplete="current-password" value={f.pw} onChange={(e) => setF({ ...f, pw: e.target.value })} /></Field>
      <button className="btn-primary" disabled={busy || !f.pw} onClick={() => run(async () => { setSetup(await api.mfaSetup(f.pw)); setF({ pw: "", code: "" }); })}>{t("mfaStart")}</button></>
    : <>
      <p className="text-sm">{t("mfaScan")}</p>
      <div className="rounded-lg bg-white p-3 w-fit"><QRCodeSVG value={setup.otpauth_uri} size={160} /></div>
      <code className="block break-all rounded bg-line/40 p-2 text-xs">{setup.secret}</code>
      <Field label={t("mfaEnterCode")}><input className="input" inputMode="numeric" autoComplete="one-time-code" value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} /></Field>
      <button className="btn-primary" disabled={busy || !f.code} onClick={() => run(async () => { const r = await api.mfaEnable(f.code); setSetup(null); setCodes(r.recovery_codes); await refresh(); toast(t("mfaOnToast")); })}>{t("mfaConfirm")}</button></>}
  </div>;
}
