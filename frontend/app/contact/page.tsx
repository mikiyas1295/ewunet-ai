import { PublicFooter, PublicNav } from "@/components/Shell";

// Set NEXT_PUBLIC_CONTACT_EMAIL when building (see frontend/.env.example). 
const email = process.env.NEXT_PUBLIC_CONTACT_EMAIL;

export default function Contact() {
  return <><PublicNav /><main className="mx-auto max-w-2xl px-4 py-10"><h1 className="text-2xl font-semibold">Contact</h1>
    {email ? <div className="mt-4 space-y-3 text-sm text-mute"><p>For support, privacy requests or to report a wrong result, write to:</p>
      <p><a className="underline" href={`mailto:${email}`}>{email}</a></p></div>
    : <p className="mt-4 text-sm text-mute">Ewunet AI is developed by a student team in the Department of Data Science, Debre Berhan University. Please contact the team through the department.</p>}
  </main><PublicFooter /></>;
}
