"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/Shell";
import { Empty, LabelBadge, StatusBadge, useLabelName } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { fmtDate, LABELS } from "@/lib/format";
import { useT } from "@/lib/i18n";
import type { Analysis, Stats } from "@/types/api";

const P = {
  face: "M4 8V5h3M17 5h3v3M20 16v3h-3M7 19H4v-3M9 10h.01M15 10h.01M9 15c2 1.5 4 1.5 6 0",
  receipt: "M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6",
  chart: "M4 20V10M10 20V4M16 20v-7M22 20H2",
  alert: "M12 4l9 16H3zM12 10v4M12 17h.01",
};
const Icon = ({ d }: { d: string }) => <svg aria-hidden viewBox="0 0 24 24" className="h-6 w-6" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={d} /></svg>;
const BAR = { ok: "bg-ok", warn: "bg-warn", bad: "bg-bad", mute: "bg-mute" };

export default function Dashboard() {
  const { t } = useT(); const { user } = useAuth(); const labelName = useLabelName();
  const [s, setS] = useState<Stats | null>(null); const [recent, setRecent] = useState<Analysis[] | null>(null); const [err, setErr] = useState("");
  useEffect(() => { Promise.all([api.stats(), api.analyses({ page_size: 5 })]).then(([a, b]) => { setS(a); setRecent(b.items); }).catch(() => setErr("Could not load your data.")); }, []);
  const stats: [string, number | string, string, string][] = [
    [t("total"), s?.total ?? "—", P.chart, "bg-brand/10 text-brand"],
    [t("deepfakeCount"), s ? (s.by_kind.image ?? 0) + (s.by_kind.video ?? 0) : "—", P.face, "bg-ok/10 text-ok"],
    [t("receiptsLabel"), s ? s.by_kind.receipt ?? 0 : "—", P.receipt, "bg-warn/10 text-warn"],
    [t("failed"), s?.failed ?? "—", P.alert, "bg-bad/10 text-bad"],
  ];
  const labels = s ? Object.entries(s.by_label) : [];
  const sum = labels.reduce((n, [, v]) => n + v, 0) || 1;
  return <AppShell>
    <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-emerald-950 via-emerald-900 to-teal-800 p-7 text-white md:p-10">
      <div aria-hidden className="absolute -right-16 -top-24 h-72 w-72 rounded-full bg-emerald-400/20 blur-3xl" />
      <h1 className="relative text-3xl font-bold md:text-4xl">{t("welcome")}{user?.full_name ? `, ${user.full_name}` : ""}</h1>
      <p className="relative mt-2 max-w-xl text-emerald-100/80">{t("tagline")}</p>
      <div className="relative mt-6 flex flex-wrap gap-3">
        <Link href="/deepfake" className="btn bg-white text-emerald-950 hover:bg-emerald-50"><Icon d={P.face} />{t("deepfake")}</Link>
        <Link href="/receipts" className="btn border border-white/30 bg-white/10 hover:bg-white/20"><Icon d={P.receipt} />{t("receipts")}</Link>
      </div>
    </section>
    {err && <p role="alert" className="mt-4 text-sm text-bad">{err}</p>}
    <div className="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-4">
      {stats.map(([l, v, d, tone]) => <div key={l} className="card lift"><span className={`grid h-11 w-11 place-items-center rounded-xl ${tone}`}><Icon d={d} /></span><p className="mt-4 text-3xl font-bold tabular-nums">{v}</p><p className="mt-1 text-sm text-mute">{l}</p></div>)}
    </div>
    <div className="mt-6 grid gap-6 lg:grid-cols-5">
      <section className="card lg:col-span-3"><h2 className="text-lg font-semibold">{t("recent")}</h2>
        {!recent ? <p className="mt-4 text-sm text-mute">{err ? "—" : t("loading")}</p> : recent.length === 0 ? <div className="mt-4"><Empty>{t("noData")}</Empty></div> :
          <ul className="mt-3 divide-y divide-line">{recent.map((a) => <li key={a.id}><Link href={`/history/${a.id}`} className="-mx-2 flex items-center gap-3 rounded-xl px-2 py-3 transition hover:bg-brand/5">
            <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-line/50 text-mute"><Icon d={a.kind === "receipt" ? P.receipt : P.face} /></span>
            <span className="min-w-0 flex-1"><span className="block truncate text-sm font-medium">{a.original_name}</span><span className="block text-xs text-mute">{t(a.kind)} · {fmtDate(a.created_at)}</span></span>
            {a.prediction ? <LabelBadge label={a.prediction.label} /> : <StatusBadge status={a.status} />}</Link></li>)}</ul>}
      </section>
      <section className="card lg:col-span-2"><h2 className="text-lg font-semibold">{t("byCategory")}</h2>
        {labels.length === 0 ? <p className="mt-4 text-sm text-mute">{t("noData")}</p> :
          <ul className="mt-4 space-y-4">{labels.map(([k, v]) => <li key={k}><div className="flex justify-between gap-3 text-sm"><span>{labelName(k)}</span><span className="font-semibold tabular-nums">{v}</span></div>
            <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-line"><div className={`h-full rounded-full ${BAR[LABELS[k]?.tone ?? "mute"]}`} style={{ width: `${(v / sum) * 100}%` }} /></div></li>)}</ul>}
        <p className="mt-6 border-t border-line pt-4 text-xs leading-relaxed text-mute">{t("disclaimer")}</p>
      </section>
    </div>
  </AppShell>;
}
