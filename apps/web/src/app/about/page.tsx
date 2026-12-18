import type { Metadata } from "next";
import Link from "next/link";
import { ContentPage } from "@/components/content-page";

export const metadata: Metadata = { title: "About" };

export default function AboutPage() {
  return <ContentPage title="About Image AutoML" intro="A planned no-code path from class descriptions to downloadable single-label image classifiers." illustration="/illustrations/project-completed.svg">
    <section><h2>What the project aims to do</h2><p>Image AutoML is designed to combine requirement analysis, licensed image collection, data preparation, sequential model training, comparison, and verified exports in one guided workflow. The goal is to make the process understandable to people without machine-learning experience.</p></section>
    <section><h2>Where it stands</h2><p>This site is a public preview with a remote product walkthrough. Authentication, image collection, training, results, and exports are not connected yet. We will distinguish completed behavior from planned capabilities as the project develops.</p></section>
    <section><h2>What guides the work</h2><p>Eligible image licenses and attribution, user ownership, private artifacts, real measurements, accessible interfaces, and clear failure states are part of the project blueprint. Actual model quality and deployment capacity must be tested before they are claimed.</p></section>
    <p><Link className="text-link" href="/docs">Read the current documentation status</Link></p>
  </ContentPage>;
}
