import type { Metadata } from "next";
import { ContentPage } from "@/components/content-page";

export const metadata: Metadata = { title: "Terms draft" };

export default function TermsPage() {
  return <ContentPage title="Terms draft" intro="A placeholder for owner and legal review before the service is offered." note="This draft is not a final agreement and does not describe a live model-training service." illustration="/illustrations/evaluating-ai-model.svg">
    <section><h2>Current preview</h2><p>The site offers informational pages and a remote product walkthrough. It does not submit work or generate a model. Account screens require owner configuration and live-flow verification before use. Inference, downloads, and hosted training are not available yet.</p></section>
    <section><h2>Questions to resolve</h2><p>Before launch, the owner must define eligibility, acceptable use, user responsibilities for class descriptions and uploads, image and model license obligations, service availability, limitation of liability, deletion requests, and contact details. These terms must match the implemented product and applicable law.</p></section>
  </ContentPage>;
}
