"use client";
import type { ReactNode } from "react";

const Stat = ({ label, value, sub }: { label: string; value: ReactNode; sub?: string }) =>
  <div className="card"><p className="text-sm text-mute">{label}</p><p className="mt-1 text-2xl font-semibold">{value}</p>{sub && <p className="mt-1 text-xs text-mute">{sub}</p>}</div>;
const Pill = ({ tone, children }: { tone: "ok" | "warn" | "bad" | "mute"; children: ReactNode }) => {
  const c = { ok: "text-ok border-ok/40 bg-ok/10", warn: "text-warn border-warn/40 bg-warn/10", bad: "text-bad border-bad/40 bg-bad/10", mute: "text-mute border-line" }[tone];
  return <span className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-medium ${c}`}>{children}</span>;
};
const Counts = ({ title, data, empty }: { title: string; data: Record<string, number>; empty: string }) => {
  const rows = Object.entries(data || {});
  return <div className="card"><h2 className="font-medium">{title}</h2>
    {rows.length === 0 ? <p className="mt-2 text-sm text-mute">{empty}</p> : <ul className="mt-2 space-y-1 text-sm">{rows.map(([k, v]) => <li key={k} className="flex justify-between"><span>{k.replace(/_/g, " ")}</span><span className="font-medium">{v}</span></li>)}</ul>}</div>;
};

export function OverviewView({ d }: { d: any }) {
  return <div className="mt-4 space-y-4">
    <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
      <Stat label="Users" value={d.users.total} sub={`${d.users.active} active`} />
      <Stat label="Analyses" value={d.analyses.total} />
      <Stat label="Last 24 hours" value={d.analyses.last_24h} />
      <Stat label="Failures (24 h)" value={Object.values<number>(d.failures_last_24h || {}).reduce((a, b) => a + b, 0)} />
    </div>
    <div className="grid gap-3 md:grid-cols-3">
      <Counts title="By type" data={d.analyses.by_kind} empty="No analyses yet." />
      <Counts title="By status" data={d.analyses.by_status} empty="No analyses yet." />
      <Counts title="Failure reasons (24 h)" data={d.failures_last_24h} empty="No failures in the last 24 hours." />
    </div></div>;
}

export function SystemView({ d }: { d: any }) {
  const used = d.storage.used_pct as number; const tone = used >= 90 ? "bad" : used >= 75 ? "warn" : "ok";
  const bar = { ok: "bg-ok", warn: "bg-warn", bad: "bg-bad" }[tone];
  const model = (m: any) => m.error ? <Pill tone="bad">Error</Pill> : !m.enabled ? <Pill tone="mute">Off</Pill> : m.loaded ? <Pill tone="ok">Loaded</Pill> : <Pill tone="warn">Enabled, not loaded yet</Pill>;
  const names: Record<string, string> = { deepfake: "Deepfake detection", receipt: "Receipt check", fake_type: "Fake type" };
  return <div className="mt-4 space-y-4">
    <div className="grid grid-cols-2 gap-3 md:grid-cols-3">
      <div className="card"><p className="text-sm text-mute">Database</p><p className="mt-2">{d.database ? <Pill tone="ok">Connected</Pill> : <Pill tone="bad">Unreachable</Pill>}</p></div>
      <div className="card"><p className="text-sm text-mute">Job runner</p><p className="mt-2 text-sm font-medium capitalize">{d.job_backend}</p><p className="mt-1 text-xs text-mute">Runs inside the API process</p></div>
      <div className="card col-span-2 md:col-span-1"><p className="text-sm text-mute">Storage</p>
        <div className="mt-2 h-2 overflow-hidden rounded-full bg-line" role="img" aria-label={`${used}% of the disk is used`}><div className={`h-full ${bar}`} style={{ width: `${Math.min(100, used)}%` }} /></div>
        <p className="mt-2 text-sm"><span className="font-medium">{used}%</span> used, {d.storage.free_gb} GB free</p>
        {tone !== "ok" && <p className="mt-1 text-xs text-bad">{tone === "bad" ? "Disk is almost full. Uploads and the database can start failing." : "Disk space is getting low."}</p>}</div>
    </div>
    <div className="card"><h2 className="font-medium">Models</h2>
      <div className="mt-3 overflow-x-auto"><table className="w-full text-left text-sm"><thead className="text-mute"><tr><th className="py-2 pr-3">Model</th><th className="py-2 pr-3">Status</th><th className="py-2 pr-3">Version</th><th className="py-2">Last error</th></tr></thead>
        <tbody>{Object.entries<any>(d.models).map(([k, m]) => <tr key={k} className="border-t border-line"><td className="py-2 pr-3">{names[k] ?? k}</td><td className="py-2 pr-3">{model(m)}</td><td className="py-2 pr-3">{m.version ?? "—"}</td><td className="py-2 text-bad">{m.error ?? "—"}</td></tr>)}</tbody></table></div></div>
    <div className="card"><h2 className="font-medium">Upload limits</h2>
      <dl className="mt-3 grid grid-cols-2 gap-3 text-sm md:grid-cols-4">
        <div><dt className="text-mute">Image size</dt><dd className="font-medium">{d.limits.max_image_mb} MB</dd></div>
        <div><dt className="text-mute">Video size</dt><dd className="font-medium">{d.limits.max_video_mb} MB</dd></div>
        <div><dt className="text-mute">Video length</dt><dd className="font-medium">{d.limits.max_video_seconds} s</dd></div>
        <div><dt className="text-mute">Frame sampling</dt><dd className="font-medium">every {d.limits.frame_interval_s} s</dd></div></dl></div>
  </div>;
}

export function RateLimitsView({ d }: { d: any }) {
  const p = d.policy;
  return <div className="mt-4 space-y-4">
    <Counts title="Active rate-limit keys right now" data={d.active_keys_by_category} empty="Nothing is being limited at the moment." />
    <div className="card"><h2 className="font-medium">Policy</h2>
      <dl className="mt-3 grid grid-cols-1 gap-3 text-sm sm:grid-cols-3">
        <div><dt className="text-mute">Failed logins before lockout</dt><dd className="font-medium">{p.login_max_failures}</dd></div>
        <div><dt className="text-mute">Lockout window</dt><dd className="font-medium">{Math.round(p.login_window_s / 60)} min</dd></div>
        <div><dt className="text-mute">Uploads per hour, per user</dt><dd className="font-medium">{p.uploads_per_hour}</dd></div></dl>
      <p className="mt-3 text-xs text-mute">{d.note} Counters reset when the API restarts.</p></div></div>;
}
