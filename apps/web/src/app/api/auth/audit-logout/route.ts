import { createServerClient } from "@supabase/ssr";
import { NextRequest, NextResponse } from "next/server";
import { publicAuthConfig } from "@/lib/auth/config";

export const runtime = "nodejs";

export async function POST(request: NextRequest) {
  const config = publicAuthConfig();
  if (!config || request.headers.get("origin") !== config.siteOrigin) {
    return NextResponse.json({ detail: "Request not allowed" }, { status: 403 });
  }
  const api = process.env.API_BASE_URL;
  const secret = process.env.AUTH_LOGIN_LIMITER_SECRET;
  if (!api || !secret) return new NextResponse(null, { status: 204 });

  const auth = createServerClient(config.url, config.key, {
    cookies: {
      getAll() { return request.cookies.getAll(); },
      setAll() {},
    },
  });
  const { data: { user } } = await auth.auth.getUser();
  if (!user?.id || !user.email) return new NextResponse(null, { status: 204 });
  try {
    const target = new URL(api);
    if (process.env.NODE_ENV === "production" && target.protocol !== "https:") {
      return new NextResponse(null, { status: 204 });
    }
    const result = await fetch(`${api.replace(/\/$/, "")}/api/v1/internal/auth-login-limit`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Internal-Auth": secret },
      body: JSON.stringify({ action: "admin_logout", email: user.email, user_id: user.id }),
      cache: "no-store",
      signal: AbortSignal.timeout(4000),
    });
    if (!result.ok) console.warn("admin_logout_audit_unavailable");
  } catch {
    console.warn("admin_logout_audit_unavailable");
  }
  return new NextResponse(null, { status: 204 });
}
