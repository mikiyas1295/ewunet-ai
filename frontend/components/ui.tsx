"use client";
import { createContext, useCallback, useContext, useEffect, useRef, useState, ReactNode } from "react";
import { LABELS } from "@/lib/format";
import { Key, useT } from "@/lib/i18n";
import { ApiError } from "@/lib/api";

/* Toasts */
const ToastCtx = createContext<(msg: string, tone?: "ok" | "bad") => void>(() => {});
export const useToast = () => useContext(ToastCtx);
export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<{ id: number; msg: string; tone: string }[]>([]);
  const push = useCallback((msg: string, tone: "ok" | "bad" = "ok") => {
    const id = Date.now() + Math.random(); setItems((s) => [...s, { id, msg, tone }]);
    setTimeout(() => setItems((s) => s.filter((i) => i.id !== id)), 5000);
  }, []);
  return <ToastCtx.Provider value={push}>{children}
    <div role="status" aria-live="polite" className="fixed bottom-4 right-4 z-50 space-y-2">
      {items.map((i) => <div key={i.id} className={`rounded-lg border bg-surface px-4 py-2 text-sm shadow ${i.tone === "bad" ? "border-bad text-bad" : "border-line"}`}>{i.msg}</div>)}
    </div></ToastCtx.Provider>;
}
export const errText = (e: unknown) => (e instanceof ApiError ? e.message : "Something went wrong. Please try again.");

/* Badge for a result label */
export function useLabelName() {
  const { t } = useT();
  return (k: string) => t(("lb_" + k) as Key) || LABELS[k]?.text || k;
}
export function LabelBadge({ label }: { label: string }) {
  const name = useLabelName();
  const l = LABELS[label] ?? { text: label, tone: "mute" as const };
  const c = { ok: "text-ok border-ok/40 bg-ok/10", warn: "text-warn border-warn/40 bg-warn/10", bad: "text-bad border-bad/40 bg-bad/10", mute: "text-mute border-line" }[l.tone];
  return <span className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-medium ${c}`}>{name(label)}</span>;
}
export function StatusBadge({ status }: { status: string }) {
  const { t } = useT();
  const c = status === "completed" ? "text-ok" : status === "failed" ? "text-bad" : "text-mute";
  return <span className={`text-xs font-medium ${c}`}>{t(("st_" + status) as Key) || status}</span>;
}

/* Modal confirm dialog */
export function Confirm({ open, title, body, confirmText, onConfirm, onCancel }: { open: boolean; title: string; body: string; confirmText: string; onConfirm: () => void; onCancel: () => void }) {
  const { t } = useT(); const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { const d = ref.current; if (!d) return; open && !d.open ? d.showModal() : !open && d.open && d.close(); }, [open]);
  return <dialog ref={ref} onClose={onCancel} className="rounded-xl border border-line bg-surface p-6 text-ink backdrop:bg-black/50">
    <h2 className="text-lg font-semibold">{title}</h2><p className="mt-2 max-w-sm text-sm text-mute">{body}</p>
    <div className="mt-5 flex justify-end gap-2"><button className="btn-ghost" onClick={onCancel}>{t("cancel")}</button><button className="btn-danger" onClick={onConfirm}>{confirmText}</button></div>
  </dialog>;
}

/* Drag-and-drop upload with client-side checks (server re-validates everything) */
export function Dropzone({ accept, maxMB, onFile, hint, file }: { accept: string[]; maxMB: number; onFile: (f: File | null) => void; hint: string; file: File | null }) {
  const { t } = useT(); const [err, setErr] = useState(""); const [over, setOver] = useState(false); const input = useRef<HTMLInputElement>(null);
  const [preview, setPreview] = useState<string | null>(null);
  useEffect(() => { if (file && file.type.startsWith("image/")) { const u = URL.createObjectURL(file); setPreview(u); return () => URL.revokeObjectURL(u); } setPreview(null); }, [file]);
  const take = (f?: File) => {
    if (!f) return;
    if (!accept.includes(f.type)) { setErr(`${t("errType")} ${accept.map((a) => a.split("/")[1]).join(", ")}.`); return; }
    if (f.size > maxMB * 1024 * 1024) { setErr(t("errSize").replace("{n}", String(maxMB))); return; }
    setErr(""); onFile(f);
  };
  return <div>
    <div role="button" tabIndex={0} aria-label="Choose a file" onClick={() => input.current?.click()} onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && input.current?.click()}
      onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)} onDrop={(e) => { e.preventDefault(); setOver(false); take(e.dataTransfer.files[0]); }}
      className={`flex min-h-40 cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed p-6 text-center text-sm ${over ? "border-brand bg-brand/5" : "border-line"}`}>
      {preview ? <img src={preview} alt="Selected file preview" className="max-h-48 rounded-lg" /> : null}
      <p className="mt-2 font-medium">{file ? `${file.name} (${(file.size / 1048576).toFixed(1)} MB)` : t("dropHere")}</p>
      <p className="mt-1 text-mute">{hint}</p>
      <input ref={input} type="file" accept={accept.join(",")} className="hidden" onChange={(e) => { take(e.target.files?.[0]); e.target.value = ""; }} />
    </div>
    {err && <p role="alert" className="mt-2 text-sm text-bad">{err}</p>}
  </div>;
}

export function Spinner() { return <span aria-hidden className="inline-block h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" />; }
export function Empty({ children }: { children: ReactNode }) { return <div className="rounded-xl border border-dashed border-line p-10 text-center text-sm text-mute">{children}</div>; }
export function Field({ label, children }: { label: string; children: ReactNode }) { return <label className="block"><span className="label">{label}</span>{children}</label>; }
