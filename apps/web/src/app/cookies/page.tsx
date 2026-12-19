import type { Metadata } from "next";
import { ContentPage } from "@/components/content-page";

export const metadata: Metadata = { title: "Cookie Policy" };

export default function CookiesPage() {
  return <ContentPage title="Cookie Policy" intro="A transparent draft describing browser storage used by the current public preview." note="The owner must review this page against the deployed site, actual cookie names, consent rules and applicable law." illustration="/illustrations/no-internet-connection.svg">
    <section><h2>Current preference storage</h2><p>The theme selector stores a light or dark preference in your browser&apos;s local storage, defaulting to light. The remote product demo does not collect typed project data.</p></section>
    <section><h2>Account storage when configured</h2><p>Secure browser cookies keep and refresh a signed-in session. Registration may keep a pending email address in tab session storage to display a masked reminder. A successful password recovery link sets a signed, short-lived, HTTP-only recovery cookie for the reset form. App-private browser caches are cleared on sign-out. The owner must verify actual cookie names, lifetimes, and behavior before launch.</p></section>
    <section><h2>Preferences and consent</h2><p>The current preview uses essential local theme preference only and does not use advertising or analytics cookies. If optional analytics, embedded media or other non-essential storage is added, the site must request consent before setting it and provide a way to change or withdraw that choice.</p></section>
    <section><h2>Later features</h2><p>An online-first PWA may add scoped caches for public documentation and selected non-sensitive summaries. It must not cache raw datasets, model weights, uploaded images or sensitive authentication responses by default.</p></section>
  </ContentPage>;
}
