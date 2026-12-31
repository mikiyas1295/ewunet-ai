"use client";
import Link from "next/link";
import { useState } from "react";
import { useT } from "@/lib/i18n";

const TEXT = {
  en: { title: "Check a face in a few steps", check: "Check media", photo: "Photo", video: "Video", up: "Upload a face photo", upv: "Upload a short video", hint: "One clear face works best", run: "Run check", checks: "What it checks", items: ["Face swaps", "Partial edits", "Generated faces"], result: "Your result shows", rows: ["Assessment", "Score", "Manipulation type", "Report"], vals: ["Plain words", "With threshold", "If flagged", "Download"] },
  am: {
  "title": "ፊትን በጥቂት እርምጃዎች ይፈትሹ",
  "check": "ሚዲያ ይፈትሹ",
  "photo": "ፎቶ",
  "video": "ቪዲዮ",
  "up": "የፊት ፎቶ ያስገቡ",
  "upv": "አጭር ቪዲዮ ያስገቡ",
  "hint": "አንድ ግልጽ ፊት ይመረጣል",
  "run": "ፍተሻ ጀምር",
  "checks": "የሚፈትሻቸው",
  "items": [
    "የፊት ቅያሪ",
    "ከፊል ለውጥ",
    "የተፈጠሩ ፊቶች"
  ],
  "result": "ውጤቱ የሚያሳየው",
  "rows": [
    "ግምገማ",
    "ነጥብ",
    "የለውጥ ዓይነት",
    "ሪፖርት"
  ],
  "vals": [
    "በቀላል ቋንቋ",
    "ከመለኪያ ጋር",
    "ከተጠረጠረ",
    "ማውረድ"
  ]
},
};
const CORNERS = ["left-5 top-5 border-l-2 border-t-2", "right-5 top-5 border-r-2 border-t-2", "bottom-5 left-5 border-b-2 border-l-2", "bottom-5 right-5 border-b-2 border-r-2"];

export function PhoneShowcase() {
  const { locale } = useT();
  const x = TEXT[locale === "am" ? "am" : "en"];
  const [video, setVideo] = useState(false);
  return <section className="mt-24"><h2 className="text-center text-3xl font-bold">{x.title}</h2>
    <div className="relative mt-10 flex flex-col items-center justify-center gap-6 overflow-hidden rounded-3xl border border-line px-4 py-16 lg:flex-row lg:gap-0"
      style={{ backgroundImage: "linear-gradient(rgb(var(--line) / .5) 1px,transparent 1px),linear-gradient(90deg,rgb(var(--line) / .5) 1px,transparent 1px)", backgroundSize: "60px 60px" }}>
      {CORNERS.map((c) => <span key={c} aria-hidden className={`absolute h-5 w-5 border-mute/50 ${c}`} />)}
      <aside className="card order-2 w-full max-w-xs lg:order-1 lg:-mr-6 lg:-rotate-6"><h3 className="font-semibold">{x.checks}</h3>
        <ul className="mt-3 divide-y divide-line">{x.items.map((i) => <li key={i} className="flex gap-3 py-3 text-sm"><span aria-hidden className="font-bold text-brand">✓</span>{i}</li>)}</ul></aside>
      <div className="relative z-10 order-1 w-full max-w-[22rem] rounded-[3rem] border-[10px] border-[#2b3834] bg-surface p-5 pb-8 shadow-2xl lg:order-2">
        <div aria-hidden className="mx-auto h-6 w-24 rounded-full bg-[#2b3834]" />
        <div className="mt-4 flex items-center justify-between text-sm"><span className="font-semibold">Ewunet AI</span><Link href="/history" className="btn-ghost px-3 py-1.5">History ›</Link></div>
        <h3 className="mt-6 text-3xl font-bold leading-tight">{x.check}</h3>
        <div className="mt-4 flex gap-2">{[x.photo, x.video].map((l, i) => <button key={l} type="button" aria-pressed={video === !!i} onClick={() => setVideo(!!i)} className={`btn border ${video === !!i ? "border-brand text-brand" : "border-line"}`}><span aria-hidden className="h-2 w-2 rounded-full bg-brand" />{l}</button>)}</div>
        <Link href="/deepfake" className="mt-3 block rounded-2xl border border-dashed border-brand/50 bg-brand/5 px-4 py-10 text-center"><span className="block font-semibold">{video ? x.upv : x.up}</span><span className="mt-1 block text-xs text-mute">{x.hint}</span></Link>
        <Link href="/deepfake" className="btn-primary mt-3 w-full py-3.5">{x.run}</Link>
      </div>
      <aside className="card order-3 w-full max-w-xs lg:-ml-6 lg:rotate-6"><h3 className="font-semibold">{x.result}</h3>
        <dl className="mt-3 divide-y divide-line">{x.rows.map((r, i) => <div key={r} className="flex justify-between gap-3 py-3 text-sm"><dt className="text-mute">{r}</dt><dd className="text-right font-semibold">{x.vals[i]}</dd></div>)}</dl></aside>
    </div>
  </section>;
}
