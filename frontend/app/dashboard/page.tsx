"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/Shell";
import { Empty, LabelBadge, StatusBadge, useLabelName } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtDate, KIND_TEXT, LABELS } from "@/lib/format";
import { useT } from "@/lib/i18n";
import type { Analysis, Stats } from "@/types/api";

export default function Dashboard() {
  const { t } = useT(); const { user } = useAuth(); const labelName = useLabelName();
  const [s, setS] = useState<Stats | null>(null); const [recent, setRecent] = useState<Analysis[] | null>(null); const [err, setErr] = useState("");
  useEffect(() => { Promise.all([api.stats(), api.analyses({ page_size: 5 })]).then(([a, b]) => { setS(a); setRecent(b.items); }).catch(() => setErr("Could not load your data.")); }, []);
  const card = (l: string, v: number | string) => <div className="card"><p className="text-sm text-mute">{l}</p><p className="mt-1 text-2xl font-semibold">{v}</p></div>;
  return <AppShell><h1 className="text-2xl font-semibold">{t("welcome")}{user?.full_name ? `, ${user.full_name}` : ""}</h1>
    {err && <p role="alert" className="mt-4 text-sm text-bad">{err}</p>}
    <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
      {card(t("total"), s?.total ?? "—")}{card(t("deepfakeCount"), s ? (s.by_kind.image ?? 0) + (s.by_kind.video ?? 0) : "—")}{card(t("receiptsLabel"), s ? (s.by_kind.receipt ?? 0) : "—")}{card(t("failed"), s?.failed ?? "—")}</div>
    <div className="mt-4 grid gap-3 sm:grid-cols-2"><Link href="/deepfake" className="card hover:border-brand">{t("deepfake")} →</Link><Link href="/receipts" className="card hover:border-brand">{t("receipts")} →</Link></div>
    {s && Object.keys(s.by_label).length > 0 && <div className="card mt-4"><h2 className="font-medium">{t("byCategory")}</h2><ul className="mt-2 space-y-1 text-sm">{Object.entries(s.by_label).map(([k, v]) => <li key={k} className="flex justify-between"><span>{labelName(k)}</span><span>{v}</span></li>)}</ul></div>}
    <h2 className="mt-6 font-medium">{t("recent")}</h2>
    {recent && recent.length === 0 ? <div className="mt-2"><Empty>{t("noData")}</Empty></div> :
      <ul className="mt-2 divide-y divide-line rounded-xl border border-line">{(recent || []).map((a) => <li key={a.id}><Link href={`/history/${a.id}`} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 hover:bg-line/30">
        <span className="text-sm">{t(a.kind)} · {fmtDate(a.created_at)}</span>{a.prediction ? <LabelBadge label={a.prediction.label} /> : <StatusBadge status={a.status} />}</Link></li>)}</ul>}
  </AppShell>;
}
