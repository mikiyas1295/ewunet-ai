"use client";
import { useState } from "react";
import { AppShell } from "@/components/Shell";
import { Runner } from "@/components/Runner";
import { api } from "@/lib/api";
import { useT } from "@/lib/i18n";

export default function Deepfake() {
  const { t } = useT(); const [mode, setMode] = useState<"image" | "video">("image");
  return <AppShell><h1 className="text-2xl font-semibold">{t("deepfake")}</h1>
    <p className="mt-1 text-sm text-mute">{t("faceOnly")}</p>
    <div role="tablist" className="mt-4 inline-flex rounded-lg border border-line p-1">
      {(["image", "video"] as const).map((m) => <button key={m} role="tab" aria-selected={mode === m} onClick={() => setMode(m)} className={`rounded-md px-4 py-1.5 text-sm ${mode === m ? "bg-brand text-white" : ""}`}>{t(m)}</button>)}</div>
    <div className="mt-4" key={mode}>
      {mode === "image"
        ? <Runner accept={["image/jpeg", "image/png", "image/webp"]} maxMB={10} hint={t("hintImage")} submit={api.uploadImage} />
        : <Runner accept={["video/mp4", "video/quicktime", "video/webm"]} maxMB={100} hint={t("hintVideo")} submit={api.uploadVideo} />}
    </div></AppShell>;
}
