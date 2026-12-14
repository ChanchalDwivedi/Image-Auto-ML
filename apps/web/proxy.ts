import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";
import { publicAuthConfig } from "./src/lib/auth/config";

export async function proxy(request: NextRequest) {
  const config = publicAuthConfig();
  if (!config) return NextResponse.next({ request });
  let response = NextResponse.next({ request });
  const refreshedCookies = new Map<string, { value: string; options: Parameters<typeof response.cookies.set>[2] }>();
  const supabase = createServerClient(config.url, config.key, {
    cookies: {
      getAll() { return request.cookies.getAll(); },
      setAll(toSet, headers) {
        toSet.forEach(({ name, value, options }) => {
          request.cookies.set(name, value);
          refreshedCookies.set(name, { value, options });
        });
        response = NextResponse.next({ request });
        refreshedCookies.forEach(({ value, options }, name) => response.cookies.set(name, value, options));
        // A refreshed Set-Cookie response must never be shared by a CDN.
        for (const name of ["Cache-Control", "Expires", "Pragma"] as const) {
          const value = headers?.[name];
          if (value) response.headers.set(name, value);
        }
        response.headers.set("Cache-Control", "private, no-store");
      },
    },
  });
  try {
    await supabase.auth.getClaims();
  } catch {
    // The protected page independently verifies identity and fails closed.
  }
  if (request.nextUrl.pathname.startsWith("/dashboard")) response.headers.set("Cache-Control", "private, no-store");
  return response;
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|webp|gif)$).*)"],
};
