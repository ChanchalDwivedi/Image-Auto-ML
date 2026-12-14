import type { Metadata } from "next";
import { ContentPage } from "@/components/content-page";

export const metadata: Metadata = { title: "Cookies draft" };

export default function CookiesPage() {
  return <ContentPage title="Cookies draft" intro="A review draft about browser storage used by the current public preview." note="The owner must review this page against the configured Supabase project and deployed site.">
    <section><h2>Current preference storage</h2><p>The theme selector stores a light, dark, or system preference in your browser&apos;s local storage. The guest demo and contact check keep typed values only in page memory during the session.</p></section>
    <section><h2>Account storage when configured</h2><p>The Supabase SSR flow uses browser cookies to keep and refresh a signed-in session. The registration flow may keep a pending email address in tab session storage to display a masked reminder. A successful password recovery link sets a signed, short-lived, HTTP-only recovery cookie for the reset form. App-private browser caches are cleared on sign-out. The owner must verify actual cookie names, lifetimes, and provider behavior before launch.</p></section>
    <section><h2>Later features</h2><p>An online-first PWA may add scoped caches. It is not connected in this preview.</p></section>
  </ContentPage>;
}
