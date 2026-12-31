import { LegalPage, Section } from "@/components/Legal";

const sections: Section[] = [
  ["Who we are", ["Ewunet AI is operated by the Ewunet AI project team, Department of Data Science, Debre Berhan University, Ethiopia. Contact us through the Contact page. Last updated: December 2026."]],
  ["What we collect", [
    "Account details: your email address, your name (optional), your language, and your password. The password is stored only as a one-way hash, never in readable form. If you turn on two-factor sign-in we also store the authenticator secret and hashes of your recovery codes.",
    "Files you submit: images, videos and receipt screenshots you choose to analyse. Receipt screenshots can contain financial details. We use them only to run the check you asked for.",
    "Results: the model's result category and score, the file name, type, size and time, and for videos the per-frame scores. If you write feedback on a result, we store that text.",
    "Technical data: a sign-in cookie, and a record of security events (sign-ins, password changes, administrator actions). Our web server may log IP addresses and request times for security and troubleshooting.",
    "Your browser also keeps your theme and language choice on your own device."]],
  ["What we do not do", [
    "We do not show ads, we do not use analytics or third-party trackers, and we do not sell your data. We do not use your files or results to train or improve any model.",
    "We use one essential cookie to keep you signed in. We do not use advertising cookies."]],
  ["How long we keep things", [
    "Uploaded files are deleted automatically after the number of days you choose in Settings (the default is 30; you can choose 1 to 365).",
    "Your results stay until you delete them. Deleting an analysis removes its file and its result.",
    "Shared report links show only the result category, never your file. They expire automatically and you can revoke them at any time. Each downloaded PDF report contains a QR code with such a link, valid for 30 days.",
    "If you delete your account, your files and results are deleted, and your email, name and password are erased from the account record.",
    "Backups are kept on the project team's own computer until the team removes them. Deleted data can remain in a backup until then."]],
  ["Who else can see your data", [
    "The service runs on the project team's computer. Network and email providers process data when they carry connections or send account emails. Administrators can see account details and counts, but the administrator pages do not show your files or file names.",
    "We may disclose information if the law requires it."]],
  ["Security", [
    "Files are stored privately and are never served publicly. Access is checked on every request. Connections use HTTPS when the service is deployed with it. No system is perfectly secure, and we cannot promise that data will never be exposed."]],
  ["Your choices", [
    "You can change your details, retention period and password in Settings, delete any analysis, and delete your account. For other requests, use the Contact page."]],
  ["Children", ["The service is intended for people aged 18 or older."]],
  ["Law and changes", [
    "The laws of Ethiopia apply. We will post changes on this page and update the date above."]],
];
export default function Privacy() { return <LegalPage title="Privacy Policy" sections={sections} />; }
