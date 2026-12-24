"use client";
import { useState } from "react";
import { AppShell } from "@/components/Shell";
import { Runner } from "@/components/Runner";
import { api } from "@/lib/api";
import { useT } from "@/lib/i18n";

export default function Receipts() {
  const { t } = useT(); const [provider, setProvider] = useState<"cbe" | "telebirr" | "">("");
  return <AppShell><h1 className="text-2xl font-semibold">{t("receipts")}</h1>
    <p className="mt-1 text-sm text-mute">{t("receiptNote")}</p>
    <div className="mt-4"><Runner accept={["image/jpeg", "image/png", "image/webp"]} maxMB={10} hint={t("hintReceipt")} disabled={!provider}
      submit={(f) => api.uploadReceipt(f, provider as "cbe" | "telebirr")}
      extra={<fieldset><legend className="label">{t("provider")}</legend><div className="flex flex-wrap gap-4 text-sm">
        {(["cbe", "telebirr"] as const).map((p) => <label key={p} className="flex items-center gap-2"><input type="radio" name="provider" checked={provider === p} onChange={() => setProvider(p)} />{t(p)}</label>)}</div>
        {!provider && <p className="mt-1 text-xs text-mute">{t("chooseProvider")}</p>}</fieldset>} /></div></AppShell>;
}
