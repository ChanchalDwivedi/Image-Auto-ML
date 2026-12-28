import { createServerClient } from "@supabase/ssr";
import { NextRequest, NextResponse } from "next/server";
import { publicAuthConfig } from "@/lib/auth/config";

/**
 * Refresh the Supabase SSR session before protected server components render.
 *
 * Server components cannot persist refreshed cookies themselves. Keeping this
 * boundary in the request proxy prevents an otherwise valid session from
 * falling into the dashboard -> login redirect loop after a token refresh or
 * frontend restart.
 */
export async function proxy(request: NextRequest) {
  const config = publicAuthConfig();
  if (!config) return NextResponse.next({ request });

  let response = NextResponse.next({ request });
  const supabase = createServerClient(config.url, config.key, {
    cookies: {
      getAll() { return request.cookies.getAll(); },
      setAll(toSet) {
        for (const { name, value } of toSet) request.cookies.set(name, value);
        response = NextResponse.next({ request });
        for (const { name, value, options } of toSet) response.cookies.set(name, value, options);
      },
    },
  });

  // This validates the user and refreshes the SSR cookies when Supabase needs
  // to rotate the access token. We intentionally do not redirect here; the
  // dashboard layout remains the single protected-route decision point.
  await supabase.auth.getUser();
  return response;
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/mfa/:path*",
    "/auth/callback",
  ],
};
