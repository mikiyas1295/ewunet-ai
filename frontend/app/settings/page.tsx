"use client";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/Shell";
import { Confirm, errText, Field, useToast } from "@/components/ui";
import { MfaCard } from "@/components/MfaCard";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useT } from "@/lib/i18n";

export default function Settings() {
  const { t, setLocale, locale } = useT(); const { user, refresh } = useAuth(); const toast = useToast(); const r = useRouter();
  const [name, setName] = useState(""); const [prefs, setPrefs] = useState({ notify_email: true, retention_days: 30 });
  const [pw, setPw] = useState({ cur: "", next: "" }); const [confirm, setConfirm] = useState(false); const [delPw, setDelPw] = useState("");
  useEffect(() => { setName(user?.full_name ?? ""); }, [user]);
  useEffect(() => { api.prefs().then(setPrefs).catch(() => {}); }, []);
  const run = (ok: string, fn: () => Promise<unknown>) => async (e?: React.FormEvent) => { e?.preventDefault(); try { await fn(); toast(ok); } catch (x) { toast(errText(x), "bad"); } };
  return <AppShell><h1 className="text-2xl font-semibold">{t("settings")}</h1><div className="mt-4 grid gap-4 md:grid-cols-2">
    <form className="card space-y-3" onSubmit={run(t("savedProfile"), async () => { await api.patchMe({ full_name: name, locale }); await refresh(); })}>
      <h2 className="font-medium">{t("profile")}</h2><Field label={t("email")}><input className="input" value={user?.email ?? ""} readOnly /></Field>
      <Field label={t("fullName")}><input className="input" maxLength={120} value={name} onChange={(e) => setName(e.target.value)} /></Field>
      <Field label={t("language")}><select className="input" value={locale} onChange={(e) => setLocale(e.target.value as "en" | "am")}><option value="en">English</option><option value="am">አማርኛ</option></select></Field>
      <button className="btn-primary">{t("save")}</button></form>
    <form className="card space-y-3" onSubmit={run(t("savedPrefs"), () => api.savePrefs(prefs))}>
      <h2 className="font-medium">{t("privNotif")}</h2>
      <Field label={t("retention")}><input className="input" type="number" min={1} max={365} value={prefs.retention_days} onChange={(e) => setPrefs({ ...prefs, retention_days: Number(e.target.value) })} /></Field>
      <p className="text-xs text-mute">{t("retentionHelp")}</p>
      <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={prefs.notify_email} onChange={(e) => setPrefs({ ...prefs, notify_email: e.target.checked })} />{t("notifyEmail")}</label>
      <button className="btn-primary">{t("save")}</button></form>
    <form className="card space-y-3" onSubmit={run(t("pwChanged"), async () => { await api.changePassword(pw.cur, pw.next); setPw({ cur: "", next: "" }); })}>
      <h2 className="font-medium">{t("changePassword")}</h2>
      <Field label={t("currentPassword")}><input className="input" type="password" autoComplete="current-password" required value={pw.cur} onChange={(e) => setPw({ ...pw, cur: e.target.value })} /></Field>
      <Field label={t("newPassword")}><input className="input" type="password" autoComplete="new-password" required value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} /></Field>
      <button className="btn-primary">{t("save")}</button></form>
    <MfaCard />
    <div className="card space-y-3 border-bad/40"><h2 className="font-medium">{t("deleteAccount")}</h2><p className="text-sm text-mute">{t("deleteWarn")}</p><Field label={t("currentPassword")}><input className="input" type="password" autoComplete="current-password" value={delPw} onChange={(e) => setDelPw(e.target.value)} /></Field><button className="btn-danger" disabled={!delPw} onClick={() => setConfirm(true)}>{t("deleteAccount")}</button></div></div>
    <Confirm open={confirm} title={t("deleteAccount")} body={t("deleteWarn")} confirmText={t("delete")} onCancel={() => setConfirm(false)}
      onConfirm={async () => { setConfirm(false); try { await api.deleteMe(delPw); await refresh(); r.push("/"); } catch (x) { toast(errText(x), "bad"); } }} />
  </AppShell>;
}
