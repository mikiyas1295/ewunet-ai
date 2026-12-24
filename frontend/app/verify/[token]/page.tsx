"use client";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { PublicFooter, PublicNav } from "@/components/Shell";
import { LabelBadge, errText } from "@/components/ui";
import { api } from "@/lib/api";
import { fmtDate, KIND_TEXT } from "@/lib/format";

export default function PublicReport() {
  const token = String(useParams().token); const [r, setR] = useState<any>(null); const [err, setErr] = useState("");
  useEffect(() => { api.publicReport(token).then(setR).catch((e) => setErr(errText(e))); }, [token]);
  return <><PublicNav /><main className="mx-auto max-w-2xl px-4 py-10"><h1 className="text-2xl font-semibold">Shared verification report</h1>
    {err && <p role="alert" className="mt-6 text-bad">{err}</p>}
    {r && <div className="card mt-6"><p className="text-sm text-mute">{KIND_TEXT[r.type as keyof typeof KIND_TEXT]} analysis · {fmtDate(r.analysed_at)} · model {r.model_version}</p>
      <div className="mt-3"><LabelBadge label={r.label} /></div><p className="mt-2">{r.summary}</p>
      <ul className="mt-4 list-disc space-y-1 pl-5 text-sm text-mute">{r.limitations.map((n: string) => <li key={n}>{n}</li>)}</ul>
      <p className="mt-4 rounded-lg bg-line/40 p-3 text-xs">{r.disclaimer}</p><p className="mt-3 text-xs text-mute">This link expires {fmtDate(r.expires_at)}. It does not include the original file.</p></div>}
  </main><PublicFooter /></>;
}
