import type { Metadata } from "next";
import { ContentPage } from "@/components/content-page";

export const metadata: Metadata = { title: "Terms of Service" };

export default function TermsPage() {
  return <ContentPage title="Terms of Service" intro="This implementation draft describes the intended service boundaries and requires owner and legal review before launch." note="Legal identity, jurisdiction, eligibility, warranty and liability terms are intentionally not invented." illustration="/illustrations/evaluating-ai-model.svg">
    <section><h2>Service scope</h2><p>The public information pages are informational. The application also contains account, project, dataset, model-training, inference and download workflows. Their availability depends on each deployment&apos;s authentication, API, storage and provider configuration. This draft does not promise that a particular workflow is enabled. Features may be unavailable, paused, queued or removed. No accuracy, availability, training duration or conversion result is guaranteed.</p></section>
    <section><h2>Acceptable use and responsibilities</h2><p>Users must provide lawful, accurate class descriptions and use the service only for permitted classification work. Do not submit unlawful, infringing, harmful, private or malicious content; attempt unauthorized access; bypass quotas; or use outputs for high-risk decisions without appropriate review.</p></section>
    <section><h2>Images, models and artifacts</h2><p>Users remain responsible for rights to supplied inputs and downstream use. Acquired images carry provenance and license metadata where available, but provider metadata is not a guarantee of ownership. Model outputs can be wrong and must be independently evaluated. Conditional export formats may be unavailable.</p></section>
    <section><h2>Deletion, suspension and support</h2><p>Users may request deletion through the configured account controls when available. Active jobs may be cancelled before deletion and retained data may have a bounded deletion lag. The contact channel is <a href="mailto:dwivedichanchal1@gmail.com">dwivedichanchal1@gmail.com</a>. Owner review must add the registered legal identity, governing law, jurisdiction, grievance process and final limitation terms.</p></section>
  </ContentPage>;
}
