import type { Metadata } from "next";
import Link from "next/link";
import { ContentPage } from "@/components/content-page";

export const metadata: Metadata = { title: "Documentation" };

export default function DocsPage() {
  return <ContentPage title="Documentation status" intro="A clear view of what this public preview does now and what the frozen blueprint plans next." note="This page describes a planning baseline, not a working training service." illustration="/illustrations/ai-analyzing-project.svg">
    <section><h2>Available in this preview</h2><ul><li>Public information pages and a responsive navigation layout.</li><li>Light and dark color preferences, with light as the default.</li><li>A remote product walkthrough video.</li><li>A contact form that checks input but does not deliver it.</li><li>Account screens and protected account flows, subject to owner configuration.</li></ul></section>
    <section><h2>Planned, not yet connected</h2><ul><li>Owned projects and model-training workflows.</li><li>Automated requirement analysis and approved image collection.</li><li>Dataset preparation, model training, evaluation, reports, and verified exports.</li><li>Prediction playground, support assistant, roaming robot, notifications, and online-first PWA.</li></ul></section>
    <section><h2>Getting started later</h2><p>Real model training will require registration, connected services, eligible source images, and measured resource capacity. Until those are verified, the <Link className="text-link" href="/#demo">remote product demo</Link> is an informational walkthrough only.</p></section>
  </ContentPage>;
}
