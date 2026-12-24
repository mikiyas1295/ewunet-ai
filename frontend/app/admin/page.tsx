"use client";
import { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/Shell";
import { errText, useToast } from "@/components/ui";
import { OverviewView, RateLimitsView, SystemView } from "@/components/AdminViews";
import { api } from "@/lib/api";
import { fmtDate } from "@/lib/format";

const TABS = ["Overview", "Users", "System", "Failures", "Logs", "Rate limits"] as const;
export default function Admin() {
  const [tab, setTab] = useState<(typeof TABS)[number]>("Overview"); const toast = useToast();
  const [res, setRes] = useState<{ tab: string; d: any } | null>(null); const data = res && res.tab === tab ? res.d : null;
  const [err, setErr] = useState(""); const [q, setQ] = useState(""); const [page, setPage] = useState(1);
  const load = useCallback(() => {
    setErr(""); setRes(null);
    const p = { Overview: api.admin.dashboard, Users: () => api.admin.users(q, page), System: api.admin.health, Failures: api.admin.failures, Logs: () => api.admin.logs(page), "Rate limits": api.admin.rateLimits }[tab]();
    p.then((d) => setRes({ tab, d })).catch((e) => setErr(errText(e)));
  }, [tab, q, page]);
  useEffect(() => { const h = setTimeout(load, 200); return () => clearTimeout(h); }, [load]);
  const patch = async (id: string, b: { is_active?: boolean; role?: string }) => { try { await api.admin.patchUser(id, b); toast("User updated."); load(); } catch (e) { toast(errText(e), "bad"); } };
  return <AppShell admin><h1 className="text-2xl font-semibold">Administration</h1>
    <p className="mt-1 text-sm text-mute">Admins can see accounts, counts and logs. Uploaded files and file names are not available here.</p>
    <div role="tablist" className="mt-4 flex flex-wrap gap-1">{TABS.map((x) => <button key={x} role="tab" aria-selected={tab === x} className={`rounded-lg px-3 py-1.5 text-sm ${tab === x ? "bg-brand text-white" : "border border-line"}`} onClick={() => { setTab(x); setPage(1); }}>{x}</button>)}</div>
    {err && <p role="alert" className="mt-4 text-sm text-bad">{err}</p>}{!data && !err && <p className="mt-4 text-mute">Loading…</p>}
    {data && tab === "Users" && <div className="mt-4"><input className="input mb-3" placeholder="Search email" aria-label="Search email" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
      <div className="overflow-x-auto rounded-xl border border-line"><table className="w-full text-left text-sm"><thead className="border-b border-line text-mute"><tr><th className="p-3">Email</th><th className="p-3">Role</th><th className="p-3">Analyses</th><th className="p-3">Joined</th><th className="p-3">Active</th><th /></tr></thead>
        <tbody>{data.items.map((u: any) => <tr key={u.id} className="border-b border-line last:border-0"><td className="p-3">{u.email}</td><td className="p-3">{u.role}</td><td className="p-3">{u.analyses}</td><td className="p-3">{fmtDate(u.created_at)}</td><td className="p-3">{u.is_active ? "Yes" : "No"}</td>
          <td className="space-x-2 whitespace-nowrap p-3"><button className="underline" onClick={() => patch(u.id, { is_active: !u.is_active })}>{u.is_active ? "Deactivate" : "Activate"}</button><button className="underline" onClick={() => patch(u.id, { role: u.role === "admin" ? "user" : "admin" })}>{u.role === "admin" ? "Make user" : "Make admin"}</button></td></tr>)}</tbody></table></div>
      <div className="mt-3 flex items-center justify-end gap-2 text-sm"><button className="btn-ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button><span>{page}</span><button className="btn-ghost" disabled={page * data.page_size >= data.total} onClick={() => setPage(page + 1)}>Next</button></div></div>}
    {data && tab === "Logs" && <div className="mt-4"><div className="overflow-x-auto rounded-xl border border-line"><table className="w-full text-left text-sm"><thead className="border-b border-line text-mute"><tr><th className="p-3">Time</th><th className="p-3">Action</th><th className="p-3">Actor</th><th className="p-3">Target</th></tr></thead>
      <tbody>{data.items.map((l: any) => <tr key={l.id} className="border-b border-line last:border-0"><td className="p-3 whitespace-nowrap">{fmtDate(l.created_at)}</td><td className="p-3">{l.action}</td><td className="p-3 font-mono text-xs">{l.actor_id?.slice(0, 8)}</td><td className="p-3 font-mono text-xs">{l.target?.slice(0, 8)}</td></tr>)}</tbody></table></div>
      <div className="mt-3 flex items-center justify-end gap-2 text-sm"><button className="btn-ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button><span>{page}</span><button className="btn-ghost" disabled={page * 50 >= data.total} onClick={() => setPage(page + 1)}>Next</button></div></div>}
    {data && tab === "Failures" && (data.items.length === 0 ? <p className="mt-4 text-sm text-mute">No failed analyses.</p> : <ul className="mt-4 divide-y divide-line rounded-xl border border-line text-sm">{data.items.map((f: any) => <li key={f.id} className="flex justify-between p-3"><span>{f.kind} · {f.error_code}</span><span className="text-mute">{fmtDate(f.created_at)}</span></li>)}</ul>)}
    {data && tab === "Overview" && <OverviewView d={data} />}
    {data && tab === "System" && <SystemView d={data} />}
    {data && tab === "Rate limits" && <RateLimitsView d={data} />}
  </AppShell>;
}
