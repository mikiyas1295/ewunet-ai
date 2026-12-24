"use client";
import { useParams, useRouter } from "next/navigation";
import { AppShell } from "@/components/Shell";
import { ResultView, usePolledAnalysis } from "@/components/Result";

export default function Details() {
  const id = String(useParams().id); const r = useRouter(); const { a, err } = usePolledAnalysis(id);
  return <AppShell><h1 className="mb-4 text-2xl font-semibold">Analysis details</h1>
    {err && <p role="alert" className="text-sm text-bad">{err}</p>}
    {a && <><p className="mb-3 truncate text-sm text-mute">File: {a.original_name}</p><ResultView a={a} onDeleted={() => r.push("/history")} /></>}
    {!a && !err && <p className="text-mute">Loading…</p>}</AppShell>;
}
