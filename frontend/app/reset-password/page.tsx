"use client";
import Link from "next/link";
import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { PublicNav } from "@/components/Shell";
import { Field, errText } from "@/components/ui";
import { api } from "@/lib/api";
import { useT } from "@/lib/i18n";

function Form() {
  const { t } = useT(); const token = useSearchParams().get("token") || ""; const [pw, setPw] = useState(""); const [err, setErr] = useState(""); const [ok, setOk] = useState(false);
  if (!token) return <p className="mt-6 text-sm text-bad">This link is missing its token.</p>;
  if (ok) return <p role="status" className="mt-6 text-sm">{t("pwUpdated")} <Link className="underline" href="/login">{t("signIn")}</Link></p>;
  return <form className="mt-6 space-y-4" onSubmit={async (e) => { e.preventDefault(); try { await api.reset(token, pw); setOk(true); } catch (x) { setErr(errText(x)); } }}>
    <Field label={t("newPassword")}><input className="input" type="password" required autoComplete="new-password" value={pw} onChange={(e) => setPw(e.target.value)} /></Field>
    {err && <p role="alert" className="text-sm text-bad">{err}</p>}<button className="btn-primary w-full">{t("setPasswordBtn")}</button></form>;
}
function Title() { const { t } = useT(); return <h1 className="text-2xl font-semibold">{t("chooseNewTitle")}</h1>; }
export default function Reset() { return <><PublicNav /><main className="mx-auto max-w-sm px-4 py-12"><Title /><Suspense><Form /></Suspense></main></>; }
