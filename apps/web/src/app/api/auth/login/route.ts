import { createServerClient } from "@supabase/ssr";
import { NextRequest, NextResponse } from "next/server";
import { publicAuthConfig } from "@/lib/auth/config";
import { loginSchema } from "@/lib/auth/validation";

export const runtime = "nodejs";

export async function POST(request: NextRequest) {
  const config = publicAuthConfig();
  const requestOrigin = request.headers.get("origin");
  const allowedOrigins = config && ["localhost", "127.0.0.1"].includes(new URL(config.siteOrigin).hostname)
    ? new Set([config.siteOrigin, "http://localhost:3000", "http://127.0.0.1:3000"])
    : new Set(config ? [config.siteOrigin] : []);
  if (!config || !requestOrigin || !allowedOrigins.has(requestOrigin)) {
    return NextResponse.json({ detail: "Request not allowed" }, { status: 403 });
  }
  let body: unknown;
  try { body = await request.json(); } catch { return NextResponse.json({ detail: "Invalid request" }, { status: 400 }); }
  const parsed = loginSchema.safeParse(body);
  if (!parsed.success) return NextResponse.json({ detail: "Invalid credentials" }, { status: 400 });

  const pendingCookies: { name: string; value: string; options?: Record<string, unknown> }[] = [];
  const auth = createServerClient(config.url, config.key, {
    cookies: {
      getAll() { return request.cookies.getAll(); },
      setAll(toSet) { pendingCookies.push(...toSet); },
    },
  });
  const result = await auth.auth.signInWithPassword(parsed.data);
  if (result.error || !result.data.session || !result.data.user) {
    console.warn(`auth_login_rejected status=${result.error?.status ?? "none"} code=${result.error?.code ?? "none"} name=${result.error?.name ?? "unknown"}`);
    return NextResponse.json({ detail: "Unable to sign in" }, { status: 401 });
  }
  // Supabase rejects password sign-in for unconfirmed accounts when email
  // confirmation is enabled. A successful session is authoritative here.
  // Rechecking an optional timestamp field caused valid confirmed users to be
  // sent through signup verification again on some Auth response versions.
  const response = NextResponse.json({ verified: true }, { headers: { "Cache-Control": "private, no-store" } });
  for (const cookie of pendingCookies) response.cookies.set(cookie.name, cookie.value, cookie.options);
  return response;
}
