import { LegalPage, Section } from "@/components/Legal";

const sections: Section[] = [
  ["Agreement", ["By creating an account or using Ewunet AI you agree to these terms. The service is operated by the Ewunet AI project team, Department of Data Science, Debre Berhan University, Ethiopia, as an academic project. Last updated: December 2026."]],
  ["What the service does", [
    "Ewunet AI gives AI-assisted assessments of whether an image, a video or a CBE/Telebirr receipt screenshot shows signs of manipulation. Results are estimates from machine-learning models. They are not proof that something is real or fake, and they are not legal, financial or forensic advice.",
    "A receipt check looks only at the picture. It cannot confirm that money was transferred. Always confirm transactions directly with the bank or Telebirr.",
    "Models can be wrong in both directions: they can miss manipulated content and flag genuine content. For high-risk financial or legal decisions, get independent verification."]],
  ["Your account", [
    "Keep your password and any recovery codes safe. You are responsible for activity under your account. You must give a real email address you control."]],
  ["Acceptable use", [
    "Only upload files you have the right to use. Do not upload illegal content or content that exploits or harms others, especially children. Do not use results to harass, threaten or falsely accuse anyone. Do not try to break, overload or bypass the service, probe other users' data, or use it to build a competing model.",
    "We may apply usage limits, and we may suspend or close accounts that break these rules."]],
  ["Your files and results", [
    "You keep your rights in what you upload. You allow us to process it only to run the checks you request and to store results as described in the Privacy Policy. We do not use your files to train models."]],
  ["Availability and changes", [
    "The service is provided as is and may be unavailable, limited or changed at any time. We may update these terms; continued use after a change means you accept it."]],
  ["Liability", [
    "Ewunet AI is an academic project offered free of charge, without any warranty. To the extent the law allows, the project team is not liable for loss caused by relying on a result."]],
  ["Law and contact", ["These terms follow the laws of Ethiopia. Questions can be sent through the Contact page."]],
];
export default function Terms() { return <LegalPage title="Terms of Service" sections={sections} />; }
