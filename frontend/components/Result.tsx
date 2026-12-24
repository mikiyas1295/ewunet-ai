"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { QRCodeSVG } from "qrcode.react";
import { api } from "@/lib/api";
import { download, fmtDate, FRIENDLY_ERRORS, KIND_TEXT } from "@/lib/format";
import { useT } from "@/lib/i18n";
import type { Analysis } from "@/types/api";
import { Confirm, errText, LabelBadge, Spinner, StatusBadge, useToast } from "@/components/ui";

/** Polls until the analysis is completed or failed. */
export function usePolledAnalysis(id: string | null) {
  const [a, setA] = useState<Analysis | null>(null); const [err, setErr] = useState("");
  useEffect(() => {
    if (!id) return; let stop = false; let timer: ReturnType<typeof setTimeout>;
    const tick = async () => {
      try { const x = await api.analysis(id); if (stop) return; setA(x); if (x.status === "completed" || x.status === "failed") return; }
      catch (e) { if (!stop) { setErr(errText(e)); return; } }
      timer = setTimeout(tick, 1500);
    };
    tick(); return () => { stop = true; clearTimeout(timer); };
  }, [id]);
  return { a, err, setA };
}

function FramesChart({ a }: { a: Analysis }) {
  const frames = a.frames || []; const th = a.prediction?.threshold ?? null;
  if (!frames.length) return null;
  return <div className="mt-4"><h3 className="mb-2 text-sm font-medium">Per-frame scores</h3>
    <div className="flex h-24 items-end gap-0.5 overflow-x-auto" role="img" aria-label="Bar chart of model score for each sampled frame">
      {frames.map((f) => <div key={f.idx} title={`${f.timestamp_s.toFixed(1)}s — ${f.score === null ? "no face" : f.score.toFixed(3)}`}
        className={`w-2 shrink-0 rounded-sm ${f.score === null ? "bg-line" : f.flagged ? "bg-bad" : "bg-brand/60"}`} style={{ height: `${f.score === null ? 6 : Math.max(4, f.score * 100)}%` }} />)}
    </div>
    <p className="mt-1 text-xs text-mute">Red bars are at or above the strict threshold{th !== null ? ` (${th.toFixed(3)})` : ""}. Grey bars had no usable face.</p></div>;
}

export function ResultView({ a, onDeleted }: { a: Analysis; onDeleted?: () => void }) {
  const { t } = useT(); const toast = useToast();
  const [confirm, setConfirm] = useState(false); const [share, setShare] = useState<{ url: string; expires_at: string } | null>(null);
  const [fb, setFb] = useState(""); const [busy, setBusy] = useState(false);
  const p = a.prediction; const d = p?.details || {};
  const act = async (fn: () => Promise<void>) => { setBusy(true); try { await fn(); } catch (e) { toast(errText(e), "bad"); } setBusy(false); };

  return <section className="card" aria-live="polite">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <div><p className="text-sm text-mute">{t(a.kind)}{a.provider ? ` · ${a.provider.toUpperCase()}` : ""} · {fmtDate(a.created_at)}</p></div>
      <StatusBadge status={a.status} />
    </div>
    {(a.status === "queued" || a.status === "processing" || a.status === "uploaded") && <div className="mt-4 flex items-center gap-2 text-sm"><Spinner />
      {a.kind === "video" && a.frames_total > 0 ? t("framesProgress").replace("{a}", String(a.frames_done)).replace("{b}", String(a.frames_total)) : t("analysing")}</div>}
    {a.status === "failed" && <p role="alert" className="mt-4 text-sm text-bad">{FRIENDLY_ERRORS[a.error_code || ""] || "The analysis could not be completed."} (code: {a.error_code || "unknown"})</p>}
    {p && <>
      <div className="mt-4 flex flex-wrap items-center gap-3"><LabelBadge label={p.label} /></div>
      <p className="mt-2">{p.summary}</p>
      {typeof d.reason === "string" && d.reason === "no_face_detected" && <p className="mt-2 text-sm text-mute">No face was found, so the face-trained model was not run.</p>}
      {p.score !== null && <dl className="mt-4 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
        <div><dt className="text-mute">{a.kind === "video" ? t("p90") : t("score")}</dt><dd className="font-medium">{p.score.toFixed(3)}</dd></div>
        {p.threshold !== null && <div><dt className="text-mute">{t("decisionThreshold")}</dt><dd className="font-medium">{p.threshold.toFixed(3)}</dd></div>}
        <div><dt className="text-mute">{t("model")}</dt><dd className="font-medium">{a.model_key}</dd></div>
        <div><dt className="text-mute">{t("version")}</dt><dd className="font-medium">{a.model_version}</dd></div></dl>}
      {p.score !== null && <p className="mt-2 text-xs text-mute">{p.score_note}</p>}

      {a.kind === "video" && <div className="mt-4 text-sm">
        <p>Frames sampled: {d.frames_sampled}, scored: {d.frames_scored}, skipped (no face): {d.frames_skipped_no_face}. {d.share_flagged !== undefined && `Flagged share: ${(d.share_flagged * 100).toFixed(0)}%, longest flagged run: ${d.longest_flagged_run}.`}</p>
        {Array.isArray(d.suspicious_timestamps) && d.suspicious_timestamps.length > 0 && <p className="mt-1">Suspicious timestamps (s): {d.suspicious_timestamps.join(", ")}</p>}
        <p className="mt-1 text-xs text-mute">Method: {d.method}</p><FramesChart a={a} /></div>}

      {a.kind === "receipt" && Array.isArray(d.regions) && d.regions.length > 0 && <p className="mt-4 text-sm">{d.regions.length} region(s) of the image were flagged by the model.</p>}
      {a.kind === "image" && d.fake_type_label && <p className="mt-4 text-sm">Model-reported type of manipulation: <strong>{String(d.fake_type_label).replace(/_/g, " ")}</strong> (a model classification, not a proven fact).</p>}
    </>}

    {a.notes.length > 0 && <div className="mt-5"><h3 className="text-sm font-medium">{t("limitations")}</h3><ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-mute">{a.notes.map((n) => <li key={n}>{n}</li>)}</ul></div>}
    {a.disclaimer && <p className="mt-4 rounded-lg bg-line/40 p-3 text-xs">{t("disclaimer")}</p>}

    {a.status === "completed" && p && <div className="mt-5 flex flex-wrap gap-2">
      <button className="btn-ghost" disabled={busy} onClick={() => act(async () => download(await api.report(a.id), `ewunet-report-${a.id.slice(0, 8)}.pdf`))}>{t("download")}</button>
      <button className="btn-ghost" disabled={busy} onClick={() => act(async () => setShare(await api.share(a.id, 72)))}>{t("share")}</button>
      <button className="btn-ghost" disabled={busy} onClick={() => act(async () => { await api.unshare(a.id); setShare(null); toast(t("toastRevoked")); })}>{t("revoke")}</button>
    </div>}
    {share && <div className="mt-4 flex flex-wrap items-center gap-4 rounded-lg border border-line p-3 text-sm">
      <QRCodeSVG value={share.url} size={96} />
      <div className="min-w-0"><p>{t("shareNote")} {fmtDate(share.expires_at)}.</p>
        <input readOnly className="input mt-2" value={share.url} onFocus={(e) => e.target.select()} aria-label="Share link" />
        <button className="btn-ghost mt-2" onClick={() => navigator.clipboard.writeText(share.url).then(() => toast(t("toastCopied")))}>{t("copyLink")}</button></div></div>}

    {a.status === "completed" && <details className="mt-5 text-sm"><summary className="cursor-pointer">{t("feedback")}</summary>
      <p className="mt-2 text-xs text-mute">{t("feedbackNote")}</p>
      <textarea className="input mt-2" rows={3} maxLength={1000} value={fb} onChange={(e) => setFb(e.target.value)} aria-label="Feedback comment" />
      <button className="btn-ghost mt-2" disabled={busy} onClick={() => act(async () => { await api.feedback(a.id, true, fb); toast(t("toastFeedback")); })}>{t("submit")}</button></details>}

    {onDeleted && <div className="mt-5 flex justify-between border-t border-line pt-4">
      <Link href="/history" className="btn-ghost">← {t("history")}</Link>
      <button className="btn-danger" onClick={() => setConfirm(true)}>{t("delete")}</button></div>}
    <Confirm open={confirm} title={t("deleteAnalysisTitle")} body={t("deleteAnalysisBody")} confirmText={t("delete")} onCancel={() => setConfirm(false)}
      onConfirm={() => { setConfirm(false); act(async () => { await api.deleteAnalysis(a.id); toast(t("toastDeleted")); onDeleted?.(); }); }} />
  </section>;
}
