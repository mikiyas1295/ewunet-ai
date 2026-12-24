import { PublicFooter, PublicNav } from "@/components/Shell";

// Set NEXT_PUBLIC_CONTACT_EMAIL when building (see frontend/.env.example). Nothing is shown as a real address until you do.
const email = process.env.NEXT_PUBLIC_CONTACT_EMAIL;

export default function Contact() {
  return <><PublicNav /><main className="mx-auto max-w-2xl px-4 py-10"><h1 className="text-2xl font-semibold">Contact</h1>
    {email ? <div className="mt-4 space-y-3 text-sm text-mute"><p>For support, privacy requests or to report a wrong result, write to:</p>
      <p><a className="underline" href={`mailto:${email}`}>{email}</a></p></div>
    : <p role="note" className="mt-4 rounded-lg border border-warn/40 bg-warn/10 p-3 text-sm">Operator: the contact address is not configured yet. Set NEXT_PUBLIC_CONTACT_EMAIL and rebuild the website.</p>}
  </main><PublicFooter /></>;
}
