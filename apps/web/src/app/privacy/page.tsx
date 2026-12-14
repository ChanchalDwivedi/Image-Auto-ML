import type { Metadata } from "next";
import { ContentPage } from "@/components/content-page";

export const metadata: Metadata = { title: "Privacy draft" };

export default function PrivacyPage() {
  return <ContentPage title="Privacy draft" intro="A review draft for the owner. It is not the final privacy notice." note="Owner and legal review are required before publication as a policy or launch of data-processing features.">
    <section><h2>Current public preview</h2><p>The guest demo and contact check run in your browser. They do not submit project descriptions, class details, names, email addresses, or messages to an application backend. The color preference is stored locally in your browser.</p></section>
    <section><h2>Account processing when configured</h2><p>Account forms are implemented but require owner Supabase setup. When enabled, Supabase Auth processes registration, email confirmation, sign-in, Google sign-in, and password recovery. The application stores a profile name and role in PostgreSQL and uses browser cookies for its session. Passwords are handled by Supabase Auth, not stored in the application database. Email delivery and Google OAuth have not yet been verified against a real project.</p></section>
    <section><h2>Planned service processing</h2><p>The blueprint also anticipates project inputs, eligible image provenance, model artifacts, playground uploads, support chats, and Gemini processing. Those training services are not connected in this preview. The final notice must describe actual providers, data use, lawful basis where applicable, and user controls before launch.</p></section>
    <section><h2>Planned retention</h2><p>The blueprint proposes short-lived playground uploads, seven-day raw dataset and chat retention, and 30-day model retention. These are requirements to implement and verify, not current operational guarantees.</p></section>
  </ContentPage>;
}
