import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";
import { publicAuthConfig } from "@/lib/auth/config";
import { callbackErrorPath, callbackKind } from "@/lib/auth/callback-kind";
import { safeNextPath } from "@/lib/auth/redirect";
import { createRecoveryCookie, recoveryCookieName, recoveryCookieOptions } from "@/lib/auth/recovery-cookie";
import { createVerificationCookie, verificationCookieName, verificationCookieOptions } from "@/lib/auth/verification-cookie";

export const runtime = "nodejs";

export async function GET(request: NextRequest) {
  const config = publicAuthConfig();
  const origin = config?.siteOrigin ?? "http://localhost:3000";
  const query = request.nextUrl.searchParams;
  const kind = callbackKind(query.get("code"), query.get("token_hash"), query.get("type"));
  const recovery = kind === "recovery";
  const errorPath = callbackErrorPath(query.get("type"));
  const destination = safeNextPath(query.get("next"));
  const redirect = (path: string) => {
    const response = NextResponse.redirect(new URL(path, origin));
    response.headers.set("Cache-Control", "private, no-store");
    response.headers.set("Referrer-Policy", "no-referrer");
    return response;
  };
  if (!config) return redirect("/login?state=unavailable");
  if (query.has("error")) return redirect(errorPath);

  const pendingCookies: { name: string; value: string; options?: Record<string, unknown> }[] = [];
  const auth = createServerClient(config.url, config.key, {
    cookies: {
      getAll() { return request.cookies.getAll(); },
      setAll(toSet) { pendingCookies.push(...toSet); },
    },
  });
  const code = query.get("code");
  const tokenHash = query.get("token_hash");
  const type = query.get("type");
  const emailConfirmation = kind === "email";
  const existingUser = await auth.auth.getUser();
  const existingUserId = !existingUser.error ? existingUser.data.user?.id : undefined;
  try {
    let error = true;
    // Only Supabase's recovery token-hash verification proves a recovery link.
    // An arbitrary OAuth or confirmation code plus ?type=recovery cannot mint it.
    if (code && (kind === "oauth" || kind === "email")) {
      const result = await auth.auth.exchangeCodeForSession(code);
      error = !!result.error;
    } else if (tokenHash && (kind === "email" || kind === "recovery") && type) {
      const result = await auth.auth.verifyOtp({ token_hash: tokenHash, type: type as "email" | "signup" | "recovery" });
      error = !!result.error;
    }
    if (error) return redirect(errorPath);
    const { data, error: userError } = await auth.auth.getUser();
    if (userError || !data.user) return redirect(errorPath);
    if (!data.user.email_confirmed_at) return redirect("/verify-email");

    if (emailConfirmation) {
      const marker = createVerificationCookie(data.user.id);
      if (!marker) return redirect("/verify-email?state=unavailable");
      // A confirmation link proves the email transition, but must not silently
      // sign a different browser into the account. Preserve cookies only when a
      // valid session already existed before this callback.
      const response = redirect(`/verify-email?state=verified&next=${encodeURIComponent(destination)}`);
      if (existingUserId === data.user.id) for (const cookie of pendingCookies) response.cookies.set(cookie.name, cookie.value, cookie.options);
      response.cookies.set(verificationCookieName, marker, verificationCookieOptions(config.siteOrigin));
      return response;
    }

    const response = redirect(recovery ? "/reset-password" : destination);
    for (const cookie of pendingCookies) response.cookies.set(cookie.name, cookie.value, cookie.options);
    if (recovery) {
      const marker = createRecoveryCookie(data.user.id);
      if (!marker) return redirect("/reset-password?state=unavailable");
      response.cookies.set(recoveryCookieName, marker, recoveryCookieOptions(config.siteOrigin));
    }
    return response;
  } catch {
    return redirect(errorPath);
  }
}
