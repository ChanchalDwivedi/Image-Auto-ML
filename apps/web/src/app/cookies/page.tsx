import type { Metadata } from "next";
import { ContentPage } from "@/components/content-page";

export const metadata: Metadata = { title: "Cookies draft" };

export default function CookiesPage() {
  return <ContentPage title="Cookies draft" intro="A review draft about browser storage used by the current public preview." note="The owner must review this page against the deployed site and any later analytics or authentication services.">
    <section><h2>Current preference storage</h2><p>The theme selector stores a light, dark, or system preference in your browser&apos;s local storage. The guest demo and contact check keep typed values only in page memory during the session.</p></section>
    <section><h2>Later features</h2><p>Authentication and an online-first PWA may need cookies or browser caches. They are not part of this public preview. This page must be updated to describe actual storage, durations, choices, and providers before those features launch.</p></section>
  </ContentPage>;
}
