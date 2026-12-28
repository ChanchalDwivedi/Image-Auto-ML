import { redirect } from "next/navigation";
import { serverAuth } from "@/lib/auth/server";

export type DashboardIdentity = { userId: string; email: string; accessToken: string };

export async function dashboardIdentity(): Promise<DashboardIdentity | null> {
  const auth = await serverAuth();
  if (!auth) return null;
  // Supabase Auth verification can transiently fail when the local Next
  // process briefly loses access to the Auth/JWKS endpoint. Retry once before
  // failing closed; the identity is still accepted only from verified
  // getUser(), never from an unverified cookie or client claim.
  let user: Awaited<ReturnType<typeof auth.auth.getUser>>["data"];
  let userError: Awaited<ReturnType<typeof auth.auth.getUser>>["error"];
  ({ data: user, error: userError } = await auth.auth.getUser());
  if (userError) {
    await new Promise((resolve) => setTimeout(resolve, 150));
    ({ data: user, error: userError } = await auth.auth.getUser());
  }
  if (userError || !user.user || !user.user.email_confirmed_at || !user.user.email) return null;
  // getUser() performs the server-side Supabase identity check. Do not add a
  // second JWKS/claims request here: a transient claims fetch failure used to
  // discard an otherwise valid session and send the user back to login.
  const { data: session, error: sessionError } = await auth.auth.getSession();
  if (sessionError || !session.session?.access_token || session.session.user?.id !== user.user.id) return null;
  return { userId: user.user.id, email: user.user.email, accessToken: session.session.access_token };
}

export async function requireDashboardIdentity(): Promise<DashboardIdentity> {
  const identity = await dashboardIdentity();
  if (!identity) {
    const auth = await serverAuth();
    const { data } = auth ? await auth.auth.getUser() : { data: { user: null } };
    if (data.user && !data.user.email_confirmed_at) redirect("/verify-email");
    redirect("/login?next=/dashboard");
  }
  return identity;
}

export function configuredApiOrigin(): string | null {
  const configured = process.env.API_BASE_URL;
  if (!configured) return null;
  try {
    const url = new URL(configured);
    const localHttp = url.protocol === "http:" && ["api", "localhost", "127.0.0.1"].includes(url.hostname);
    if ((url.protocol !== "https:" && !localHttp) || url.username || url.password ||
        url.pathname !== "/" || url.search || url.hash) return null;
    return url.origin;
  } catch { return null; }
}

export async function serverDashboardGet<T>(path: string, token: string): Promise<T | null> {
  const origin = configuredApiOrigin();
  if (!origin) return null;
  try {
    const response = await fetch(`${origin}${path}`, { headers: { Authorization: `Bearer ${token}` },
      cache: "no-store", signal: AbortSignal.timeout(5000) });
    return response.ok ? await response.json() as T : null;
  } catch { return null; }
}
