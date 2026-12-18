export type PublicAuthConfig = { url: string; key: string; siteOrigin: string };

export function publicAuthConfig(): PublicAuthConfig | null {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  // Accept the older Supabase anon-key name used by existing local setups.
  const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY ?? process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  // Local development has a safe loopback default. Production must set its own origin.
  const site = process.env.NEXT_PUBLIC_SITE_URL ?? "http://127.0.0.1:3000";
  if (!url || !key || !site) return null;
  try {
    const authUrl = new URL(url);
    const siteUrl = new URL(site);
    const local = (candidate: URL) => ["localhost", "127.0.0.1"].includes(candidate.hostname);
    if (
      (authUrl.protocol !== "https:" && !(local(authUrl) && authUrl.protocol === "http:")) ||
      (siteUrl.protocol !== "https:" && !(local(siteUrl) && siteUrl.protocol === "http:")) ||
      authUrl.username || authUrl.password || siteUrl.username || siteUrl.password ||
      authUrl.pathname !== "/" || siteUrl.pathname !== "/" ||
      authUrl.search || siteUrl.search || authUrl.hash || siteUrl.hash
    ) return null;
    return { url: authUrl.origin, key, siteOrigin: siteUrl.origin };
  } catch {
    return null;
  }
}
