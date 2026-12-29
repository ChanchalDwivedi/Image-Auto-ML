import type { NextConfig } from "next";

function localSupabaseConnectSource(): string | null {
  if (process.env.NODE_ENV !== "development") return null;
  const configuredUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
  if (!configuredUrl) return null;
  try {
    const url = new URL(configuredUrl);
    if (
      url.protocol !== "http:" ||
      !["localhost", "127.0.0.1"].includes(url.hostname) ||
      url.username || url.password || url.pathname !== "/" || url.search || url.hash
    ) return null;
    return url.origin;
  } catch {
    return null;
  }
}

const connectSources = [
  "'self'",
  localSupabaseConnectSource(),
  "https://*.supabase.co",
  "https://challenges.cloudflare.com",
].filter((source): source is string => Boolean(source));

const upgradeInsecureRequests = process.env.NEXT_PUBLIC_SITE_URL?.startsWith("https://")
  ? ["upgrade-insecure-requests"]
  : [];

const nextConfig: NextConfig = {
  reactStrictMode: true,
  allowedDevOrigins: ["127.0.0.1"],
  async headers() {
    return [{
      source: "/:path*",
      headers: [
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        { key: "X-Frame-Options", value: "DENY" },
        { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
        { key: "Content-Security-Policy", value: [
          "default-src 'self'",
          "base-uri 'self'",
          "object-src 'none'",
          "frame-ancestors 'none'",
          "form-action 'self'",
          "script-src 'self' 'unsafe-inline' https://challenges.cloudflare.com",
          "style-src 'self' 'unsafe-inline'",
          "img-src 'self' data: blob: https:",
          "media-src 'self' https://*.supabase.co blob:",
          "font-src 'self' data:",
          `connect-src ${connectSources.join(" ")}`,
          "frame-src https://challenges.cloudflare.com",
          ...upgradeInsecureRequests,
        ].join("; ") },
      ],
    }];
  },
};

export default nextConfig;
