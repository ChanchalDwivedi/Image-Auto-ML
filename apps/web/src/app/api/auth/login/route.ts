import { createServerClient } from "@supabase/ssr";
import { NextRequest, NextResponse } from "next/server";
import { publicAuthConfig } from "@/lib/auth/config";
import { loginSchema } from "@/lib/auth/validation";

export const runtime = "nodejs";

export async function POST(request: NextRequest) {
  const config = publicAuthConfig();
  if (!config || request.headers.get("origin") !== config.siteOrigin) {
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
  if (!result.data.user.email_confirmed_at) {
    await auth.auth.signOut({ scope: "local" });
    const response = NextResponse.json({ verified: false }, { status: 403 });
    for (const cookie of pendingCookies) response.cookies.set(cookie.name, cookie.value, cookie.options);
    return response;
  }
  const response = NextResponse.json({ verified: true }, { headers: { "Cache-Control": "private, no-store" } });
  for (const cookie of pendingCookies) response.cookies.set(cookie.name, cookie.value, cookie.options);
  return response;
}
