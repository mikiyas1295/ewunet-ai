"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/Shell";
import { Confirm, Empty, errText, LabelBadge, StatusBadge, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { download, fmtDate, KIND_TEXT } from "@/lib/format";
import { Key, useT } from "@/lib/i18n";
import type { Analysis, Page } from "@/types/api";

export default function History() {
  const { t } = useT(); const toast = useToast();
  const [f, setF] = useState({ kind: "", status: "", q: "", date_from: "", date_to: "" }); const [page, setPage] = useState(1);
  const [data, setData] = useState<Page<Analysis> | null>(null); const [err, setErr] = useState(""); const [del, setDel] = useState<string | null>(null);
  const load = useCallback(() => api.analyses({ ...f, date_from: f.date_from ? new Date(f.date_from).toISOString() : "", date_to: f.date_to ? new Date(f.date_to + "T23:59:59").toISOString() : "", page, page_size: 15 }).then(setData).catch((e) => setErr(errText(e))), [f, page]);
  useEffect(() => { const h = setTimeout(load, 250); return () => clearTimeout(h); }, [load]);
  const set = (k: string, v: string) => { setPage(1); setF({ ...f, [k]: v }); };
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;
  return <AppShell><h1 className="text-2xl font-semibold">{t("history")}</h1>
    <div className="mt-4 grid gap-2 sm:grid-cols-5">
      <input className="input sm:col-span-2" placeholder={t("search")} aria-label={t("search")} value={f.q} onChange={(e) => set("q", e.target.value)} />
      <select className="input" aria-label="Type" value={f.kind} onChange={(e) => set("kind", e.target.value)}><option value="">{t("all")}</option><option value="image">{t("image")}</option><option value="video">{t("video")}</option><option value="receipt">{t("receipt")}</option></select>
      <input className="input" type="date" aria-label={t("from")} value={f.date_from} onChange={(e) => set("date_from", e.target.value)} />
      <input className="input" type="date" aria-label={t("to")} value={f.date_to} onChange={(e) => set("date_to", e.target.value)} /></div>
    <select className="input mt-2 w-auto" aria-label="Status" value={f.status} onChange={(e) => set("status", e.target.value)}><option value="">{t("allStatuses")}</option>{["queued", "processing", "completed", "failed"].map((s) => <option key={s} value={s}>{t(("st_" + s) as Key)}</option>)}</select>
    {err && <p role="alert" className="mt-4 text-sm text-bad">{err}</p>}
    {data && data.items.length === 0 ? <div className="mt-4"><Empty>{t("noData")}</Empty></div> : data && <div className="mt-4 overflow-x-auto rounded-xl border border-line"><table className="w-full text-left text-sm">
      <thead className="border-b border-line text-mute"><tr><th className="p-3">{t("date")}</th><th className="p-3">{t("type")}</th><th className="p-3">{t("file")}</th><th className="p-3">{t("result")}</th><th className="p-3"></th></tr></thead>
      <tbody>{data.items.map((a) => <tr key={a.id} className="border-b border-line last:border-0">
        <td className="p-3 whitespace-nowrap">{fmtDate(a.created_at)}</td><td className="p-3">{t(a.kind)}{a.provider ? ` (${a.provider.toUpperCase()})` : ""}</td><td className="max-w-[14rem] truncate p-3">{a.original_name}</td>
        <td className="p-3">{a.prediction ? <LabelBadge label={a.prediction.label} /> : <StatusBadge status={a.status} />}</td>
        <td className="space-x-2 whitespace-nowrap p-3"><Link className="underline" href={`/history/${a.id}`}>{t("details")}</Link>
          {a.status === "completed" && <button className="underline" onClick={() => api.report(a.id).then((b) => download(b, `ewunet-report-${a.id.slice(0, 8)}.pdf`)).catch((e) => toast(errText(e), "bad"))}>{t("pdf")}</button>}
          <button className="text-bad underline" onClick={() => setDel(a.id)}>{t("delete")}</button></td></tr>)}</tbody></table></div>}
    <div className="mt-3 flex items-center justify-between text-sm"><span className="text-mute">{data ? `${data.total} ${t("totalCount")}` : ""}</span>
      <div className="flex items-center gap-2"><button className="btn-ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}>{t("previous")}</button><span>{page} / {pages}</span><button className="btn-ghost" disabled={page >= pages} onClick={() => setPage(page + 1)}>{t("next")}</button></div></div>
    <Confirm open={!!del} title={t("deleteAnalysisTitle")} body={t("deleteAnalysisBody")} confirmText={t("delete")} onCancel={() => setDel(null)}
      onConfirm={async () => { const id = del!; setDel(null); try { await api.deleteAnalysis(id); toast(t("toastDeleted")); load(); } catch (e) { toast(errText(e), "bad"); } }} />
  </AppShell>;
}
