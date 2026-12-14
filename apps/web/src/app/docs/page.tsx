import type { Metadata } from "next";
import Link from "next/link";
import { ContentPage } from "@/components/content-page";

export const metadata: Metadata = { title: "Documentation" };

export default function DocsPage() {
  return <ContentPage title="Documentation status" intro="A clear view of what this public preview does now and what the frozen blueprint plans next." note="This page describes a planning baseline, not a working training service.">
    <section><h2>Available in this preview</h2><ul><li>Public information pages and a responsive navigation layout.</li><li>Light, dark, and system color preferences.</li><li>A browser-only guest form that validates class and architecture choices and displays a local summary.</li><li>A contact form that checks input but does not deliver it.</li><li>Account forms, SSR protection, an API profile endpoint, and database migration code. They require owner Supabase configuration; real email and Google flows have not been verified.</li></ul></section>
    <section><h2>Planned, not yet connected</h2><ul><li>Owned projects and model-training workflows.</li><li>Gemini requirement analysis and licensed image acquisition.</li><li>Dataset preparation, five architecture training adapters, evaluation, reports, and verified exports.</li><li>Prediction playground, support assistant, roaming robot, notifications, and online-first PWA.</li></ul></section>
    <section><h2>Getting started later</h2><p>Real model training will require registration, working backend services, eligible source images, and measured resource capacity. Until those are verified, the <Link className="text-link" href="/#demo">guest demo</Link> is a local input preview only.</p></section>
  </ContentPage>;
}
