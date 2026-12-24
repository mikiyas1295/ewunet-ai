"use client";
import { useState } from "react";
import { useT } from "@/lib/i18n";
import type { Analysis } from "@/types/api";
import { Dropzone, errText, Spinner } from "@/components/ui";
import { ResultView, usePolledAnalysis } from "@/components/Result";

/** Upload form + live result. `submit` performs the real API call. */
export function Runner({ accept, maxMB, hint, submit, extra, disabled }: { accept: string[]; maxMB: number; hint: string; submit: (f: File) => Promise<Analysis>; extra?: React.ReactNode; disabled?: boolean }) {
  const { t } = useT(); const [file, setFile] = useState<File | null>(null); const [id, setId] = useState<string | null>(null); const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  const { a, err: pollErr } = usePolledAnalysis(id);
  return <div className="space-y-4">
    <div className="card space-y-4"><Dropzone accept={accept} maxMB={maxMB} hint={hint} file={file} onFile={setFile} />{extra}
      {err && <p role="alert" className="text-sm text-bad">{err}</p>}
      <button className="btn-primary" disabled={!file || busy || disabled} onClick={async () => { setBusy(true); setErr(""); setId(null); try { setId((await submit(file!)).id); } catch (e) { setErr(errText(e)); } setBusy(false); }}>
        {busy ? <><Spinner /> {t("uploading")}</> : t("analyse")}</button></div>
    {pollErr && <p role="alert" className="text-sm text-bad">{pollErr}</p>}
    {a && <ResultView a={a} onDeleted={() => { setId(null); setFile(null); }} />}
  </div>;
}
