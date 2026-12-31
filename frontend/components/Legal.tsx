import { PublicFooter, PublicNav } from "@/components/Shell";

export type Section = [heading: string, paragraphs: string[]];

/** Legal pages are plain text. */
export function LegalPage({ title, sections }: { title: string; sections: Section[] }) {
  return <><PublicNav /><main className="mx-auto max-w-2xl px-4 py-10">
    <h1 className="text-2xl font-semibold">{title}</h1>
    <div className="mt-6 space-y-6">{sections.map(([h, ps]) => <section key={h}><h2 className="font-semibold">{h}</h2>
      <div className="mt-2 space-y-2 text-sm text-mute">{ps.map((p, i) => <p key={i}>{p}</p>)}</div></section>)}</div>
  </main><PublicFooter /></>;
}
