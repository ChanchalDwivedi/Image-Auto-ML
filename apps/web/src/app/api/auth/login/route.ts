import { createServerClient } from "@supabase/ssr";
import { NextRequest, NextResponse } from "next/server";
import { publicAuthConfig } from "@/lib/auth/config";
import { loginRequestSchema } from "@/lib/auth/validation";
import { safeLogField } from "@/lib/security/safe-log";

export const runtime = "nodejs";

async function loginLimit(action: "reserve" | "failure" | "success" | "admin_login", email: string, request: NextRequest, userId?: string) {
  const api = process.env.API_BASE_URL;
  const secret = process.env.AUTH_LOGIN_LIMITER_SECRET;
  const dev = process.env.NODE_ENV !== "production";
  const headerName = process.env.AUTH_CLIENT_IP_HEADER?.toLowerCase();
  const trustedHeaders = new Set(["cf-connecting-ip", "x-real-ip"]);
  const ip = dev ? "127.0.0.1" : (headerName && trustedHeaders.has(headerName) ? request.headers.get(headerName) : null);
  try {
    const target = new URL(api ?? "");
    const internalApi = target.protocol === "http:" && ["api", "localhost", "127.0.0.1"].includes(target.hostname);
    if (!dev && target.protocol !== "https:" && !internalApi) return { ok: false, status: 503, retryAfter: null };
  } catch { return { ok: false, status: 503, retryAfter: null }; }
  if (!api || !secret || !ip) {
    const reason = !api ? "api_url" : !secret ? "secret" : "client_ip";
    console.warn(`auth_login_limiter_unavailable reason=${reason}`);
    return { ok: false, status: 503, retryAfter: null };
  }
  try {
    const response = await fetch(`${api.replace(/\/$/, "")}/api/v1/internal/auth-login-limit`, {
      method: "POST", headers: { "Content-Type": "application/json", "X-Internal-Auth": secret },
      body: JSON.stringify({ action, email, client_ip: ip, user_id: userId }), cache: "no-store", signal: AbortSignal.timeout(4000),
    });
    return { ok: response.ok, status: response.status, retryAfter: response.headers.get("retry-after") };
  } catch { return { ok: false, status: 503, retryAfter: null }; }
}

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
  const parsed = loginRequestSchema.safeParse(body);
  if (!parsed.success) return NextResponse.json({ detail: "Invalid credentials" }, { status: 400 });

  const pendingCookies: { name: string; value: string; options?: Record<string, unknown> }[] = [];
  const auth = createServerClient(config.url, config.key, {
    cookies: {
      getAll() { return request.cookies.getAll(); },
      setAll(toSet) { pendingCookies.push(...toSet); },
    },
  });
  const { captchaToken, ...credentials } = parsed.data;
  const reserved = await loginLimit("reserve", credentials.email, request);
  if (!reserved.ok) {
    if (reserved.status === 429) return NextResponse.json({ detail: "Too many attempts. Please try again later." }, { status: 429, headers: { "Retry-After": reserved.retryAfter ?? "900", "Cache-Control": "no-store" } });
    console.warn("auth_login_limiter_unavailable");
    return NextResponse.json({ detail: "Authentication temporarily unavailable. Please try again shortly." }, { status: 503 });
  }
  const result = await auth.auth.signInWithPassword({ ...credentials, options: { captchaToken } });
  if (result.error || !result.data.session || !result.data.user) {
    await loginLimit("failure", credentials.email, request);
    console.warn(`auth_login_rejected status=${safeLogField(result.error?.status)} code=${safeLogField(result.error?.code)} name=${safeLogField(result.error?.name)}`);
    return NextResponse.json({ detail: "Unable to sign in" }, { status: 401 });
  }
  const cleared = await loginLimit("success", credentials.email, request);
  if (!cleared.ok) {
    console.error("auth_login_counter_reset_failed");
    return NextResponse.json({ detail: "Authentication temporarily unavailable. Please try again shortly." }, { status: 503 });
  }
  const audit = await loginLimit("admin_login", credentials.email, request, result.data.user.id);
  if (!audit.ok) console.warn("admin_login_audit_unavailable");
  // Supabase rejects password sign-in for unconfirmed accounts when email
  // confirmation is enabled. A successful session is authoritative here.
  // Rechecking an optional timestamp field caused valid confirmed users to be
  // sent through signup verification again on some Auth response versions.
  const response = NextResponse.json({ verified: true }, { headers: { "Cache-Control": "private, no-store" } });
  for (const cookie of pendingCookies) response.cookies.set(cookie.name, cookie.value, cookie.options);
  return response;
}
