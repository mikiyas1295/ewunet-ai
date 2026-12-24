"use client";
import Link from "next/link";
import { PublicFooter, PublicNav } from "@/components/Shell";
import { useT } from "@/lib/i18n";

export default function Landing() {
  const { t } = useT();
  const steps = [[t("s1t"), t("s1b")], [t("s2t"), t("s2b")], [t("s3t"), t("s3b")]];
  return <><PublicNav /><main className="mx-auto max-w-6xl px-4">
    <section className="grid items-center gap-10 py-16 md:grid-cols-[1.3fr_1fr] md:py-24"><div><h1 className="text-4xl font-bold leading-tight md:text-6xl md:leading-[1.08]">{t("tagline")}</h1>
      <p className="mt-6 max-w-xl text-lg leading-relaxed text-mute">{t("heroSub")}</p>
      <div className="mt-8 flex flex-wrap gap-3"><Link href="/register" className="btn-primary">{t("signUp")}</Link><Link href="/login" className="btn-ghost">{t("signIn")}</Link></div></div>
      <ol className="space-y-3">{steps.map(([h], i) => <li key={i} className="card lift flex items-center gap-4"><span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-brand/10 font-bold text-brand">{i + 1}</span><span className="font-semibold">{h}</span></li>)}</ol></section>
    <section className="grid gap-4 md:grid-cols-2">
      <div className="card lift border-t-4 border-t-brand"><h2 className="text-xl font-semibold">{t("deepfakeTitle")}</h2><p className="mt-2 text-sm text-mute">{t("deepfakeBody")}</p></div>
      <div className="card lift border-t-4 border-t-brand"><h2 className="text-xl font-semibold">{t("receiptTitle")}</h2><p className="mt-2 text-sm text-mute">{t("receiptBody")}</p></div>
    </section>
    <section className="mt-12"><h2 className="text-xl font-semibold">{t("howItWorks")}</h2><ol className="mt-4 grid gap-4 md:grid-cols-3">
      {steps.map(([h, b], i) => <li key={i} className="card lift"><p className="text-sm text-mute">{t("step")} {i + 1}</p><p className="font-medium">{h}</p><p className="mt-1 text-sm text-mute">{b}</p></li>)}</ol></section>
    <section className="mt-12 grid gap-4 md:grid-cols-2">
      <div className="card"><h2 className="font-semibold">{t("privTitle")}</h2><ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-mute"><li>{t("priv1")}</li><li>{t("priv2")}</li><li>{t("priv3")}</li><li>{t("priv4")}</li></ul></div>
      <div className="card"><h2 className="font-semibold">{t("limitsTitle")}</h2><p className="mt-2 text-sm text-mute">{t("faceOnly")} {t("limitsBody")}</p></div>
    </section>
    <p className="mt-8 rounded-lg bg-line/40 p-3 text-xs">{t("disclaimer")}</p>
  </main><PublicFooter /></>;
}
