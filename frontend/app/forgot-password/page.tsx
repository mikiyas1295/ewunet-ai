"use client";
import { useState } from "react";
import { PublicNav } from "@/components/Shell";
import { Field, errText } from "@/components/ui";
import { api } from "@/lib/api";
import { useT } from "@/lib/i18n";

export default function Forgot() {
  const { t } = useT(); const [email, setEmail] = useState(""); const [msg, setMsg] = useState(""); const [err, setErr] = useState("");
  return <><PublicNav /><main className="mx-auto max-w-sm px-4 py-12"><h1 className="text-2xl font-semibold">{t("resetTitle")}</h1>
    {msg ? <p role="status" className="mt-6 text-sm">{msg}</p> : <form className="mt-6 space-y-4" onSubmit={async (e) => { e.preventDefault(); try { setMsg((await api.forgot(email)).message); } catch (x) { setErr(errText(x)); } }}>
      <Field label={t("email")}><input className="input" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
      {err && <p role="alert" className="text-sm text-bad">{err}</p>}<button className="btn-primary w-full">{t("sendReset")}</button></form>}</main></>;
}
