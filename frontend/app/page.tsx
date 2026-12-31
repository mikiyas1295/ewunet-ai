"use client";
import Link from "next/link";
import { PhoneShowcase } from "@/components/PhoneShowcase";
import { PublicFooter, PublicNav } from "@/components/Shell";
import { useT } from "@/lib/i18n";

const FACE = "M4 8V5h3M17 5h3v3M20 16v3h-3M7 19H4v-3M9 10h.01M15 10h.01M9 15c2 1.5 4 1.5 6 0";
const RECEIPT = "M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6";
const DARK = "bg-gradient-to-b from-[#022c22] to-emerald-900 text-white";
const TEXT = {
  en: { ticks: ["Plain-language results", "Downloadable reports", "English and አማርኛ"], face: ["Face swaps, partial edits and generated faces", "Confidence score", "Photos and short videos"], rec: ["CBE and Telebirr screenshots", "Looks for visual signs of editing", "Experimental: does not confirm payment"], flow: "From upload to answer", inputs: ["Photo", "Video", "Receipt"], outputs: ["Assessment", "Score", "Report"] },
  am: {
  "ticks": [
    "ለመረዳት ቀላል ውጤቶች",
    "ሊወርዱ የሚችሉ ሪፖርቶች",
    "ኢንግሊሽ እና አማርኛ"
  ],
  "face": [
    "የፊት ቅያሪ፣ ከፊል ለውጥ እና በAI የተፈጠሩ ፊቶች",
    "የእርግጠኝነት ነጥብ",
    "ፎቶዎች እና አጫጭር ቪዲዮዎች"
  ],
  "rec": [
    "የCBE እና የቴሌብር ደረሰኞች",
    "የመስተካከል ምልክቶችን ይፈልጋል",
    "ሙከራ ላይ ያለ፤ ክፍያን አያረጋግጥም"
  ],
  "flow": "ከመለጠፍ እስከ ውጤት",
  "inputs": [
    "ፎቶ",
    "ቪዲዮ",
    "ደረሰኝ"
  ],
  "outputs": [
    "ግምገማ",
    "ነጥብ",
    "ሪፖርት"
  ]
},
};

export default function Landing() {
  const { t, locale } = useT();
  const x = TEXT[locale === "am" ? "am" : "en"];
  const tools = [
    { h: t("deepfakeTitle"), b: t("deepfakeBody"), d: FACE, list: x.face, href: "/deepfake" },
    { h: t("receiptTitle"), b: t("receiptBody"), d: RECEIPT, list: x.rec, href: "/receipts" },
  ];
  const steps = [[t("s1t"), t("s1b")], [t("s2t"), t("s2b")], [t("s3t"), t("s3b")]];
  const column = (items: string[]) => <ul className="grid gap-3">{items.map((i) => <li key={i} className="rounded-2xl border border-line bg-surface px-5 py-4 text-center font-semibold">{i}</li>)}</ul>;
  const arrow = <span aria-hidden className="text-center text-3xl text-brand md:px-2"><span className="hidden md:inline">→</span><span className="md:hidden">↓</span></span>;
  return <><PublicNav /><main>
    <section className={`relative overflow-hidden px-4 pb-32 pt-20 text-center md:pt-28 ${DARK}`}>
      <div aria-hidden className="absolute inset-0 opacity-[.07]" style={{ backgroundImage: "linear-gradient(#fff 1px,transparent 1px),linear-gradient(90deg,#fff 1px,transparent 1px)", backgroundSize: "44px 44px" }} />
      <div aria-hidden className="absolute inset-x-0 bottom-0 h-52" style={{ background: "radial-gradient(ellipse 60% 100% at 50% 100%,rgb(52 211 153 / .4),transparent 70%)" }} />
      <div className="relative mx-auto max-w-4xl">
        <p className="inline-block rounded-full border border-white/20 bg-white/10 px-4 py-1.5 text-sm text-emerald-100">{t("app")}</p>
        <h1 className="mt-6 text-4xl font-bold leading-tight md:text-6xl">{t("tagline")}</h1>
        <p className="mx-auto mt-6 max-w-2xl text-lg leading-relaxed text-emerald-100/80">{t("heroSub")}</p>
        <div className="mt-9 flex flex-wrap justify-center gap-3">
          <Link href="/register" className="btn rounded-full bg-white px-7 py-3.5 text-base text-emerald-950 hover:bg-emerald-50">{t("signUp")} →</Link>
          <Link href="/login" className="btn rounded-full border border-white/30 px-7 py-3.5 text-base hover:bg-white/10">{t("signIn")}</Link>
        </div>
        <ul className="mt-12 flex flex-wrap justify-center gap-x-9 gap-y-2 text-sm text-emerald-100/75">{x.ticks.map((i) => <li key={i}><span aria-hidden className="mr-1.5 font-bold text-emerald-300">✓</span>{i}</li>)}</ul>
      </div>
    </section>
    <div className="mx-auto max-w-6xl px-4">
      <section className="relative -mt-20 grid gap-5 md:grid-cols-2">{tools.map((c) => <article key={c.href} className="card lift p-8">
        <span className="grid h-14 w-14 place-items-center rounded-2xl bg-brand/10 text-brand"><svg aria-hidden viewBox="0 0 24 24" className="h-7 w-7" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={c.d} /></svg></span>
        <h2 className="mt-5 text-xl font-bold">{c.h}</h2><p className="mt-3 leading-relaxed text-mute">{c.b}</p>
        <ul className="mt-5 grid gap-2 text-sm text-mute">{c.list.map((i) => <li key={i} className="flex gap-2.5"><span aria-hidden className="font-bold text-brand">✓</span>{i}</li>)}</ul>
        <Link href={c.href} className="mt-6 inline-block text-sm font-semibold text-brand">{c.h} →</Link></article>)}
      </section>
      <section className="mt-24"><h2 className="text-center text-3xl font-bold">{x.flow}</h2>
        <div className="mt-10 grid items-center gap-4 md:grid-cols-[1fr_auto_auto_auto_1fr]">
          {column(x.inputs)}{arrow}
          <div className="mx-auto grid h-36 w-36 place-items-center rounded-full bg-brand text-center text-lg font-bold text-white shadow-[0_0_60px_rgb(16_185_129/.45)]">{t("app")}</div>
          {arrow}{column(x.outputs)}
        </div>
      </section>
      <PhoneShowcase />
      <section className="mt-24"><h2 className="text-center text-3xl font-bold">{t("howItWorks")}</h2>
        <ol className="mt-10 grid gap-5 md:grid-cols-3">{steps.map(([h, b], i) => <li key={h} className="card lift"><span className="text-5xl font-bold text-brand/30">0{i + 1}</span><h3 className="mt-3 text-lg font-semibold">{h}</h3><p className="mt-2 text-sm leading-relaxed text-mute">{b}</p></li>)}</ol>
      </section>
      <section className="mt-24 grid gap-5 md:grid-cols-2">
        <div className="card p-8"><h2 className="text-xl font-bold">{t("privTitle")}</h2><ul className="mt-4 space-y-3 text-sm text-mute">{[t("priv1"), t("priv2"), t("priv3"), t("priv4")].map((i) => <li key={i} className="flex gap-3"><span aria-hidden className="font-bold text-brand">✓</span>{i}</li>)}</ul></div>
        <div className="card border-l-4 border-l-warn p-8"><h2 className="text-xl font-bold">{t("limitsTitle")}</h2><p className="mt-4 text-sm leading-relaxed text-mute">{t("faceOnly")} {t("limitsBody")}</p><p className="mt-4 rounded-xl bg-line/40 p-4 text-xs leading-relaxed">{t("disclaimer")}</p></div>
      </section>
      <section className={`mt-24 rounded-3xl px-6 py-14 text-center ${DARK}`}><h2 className="text-3xl font-bold">{t("tagline")}</h2>
        <Link href="/register" className="btn mt-7 rounded-full bg-white px-8 py-3.5 text-base text-emerald-950 hover:bg-emerald-50">{t("signUp")} →</Link></section>
    </div>
  </main><PublicFooter /></>;
}
