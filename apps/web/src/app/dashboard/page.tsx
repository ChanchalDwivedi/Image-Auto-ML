import { redirect } from "next/navigation";
import { z } from "zod";
import { LogoutButton } from "@/components/auth/logout-button";
import { serverAuth } from "@/lib/auth/server";

export const dynamic = "force-dynamic";

const profileSchema = z.object({
  id: z.string().uuid(), full_name: z.string(), email: z.email(), role: z.enum(["user", "admin"]), created_at: z.string(),
});

async function loadOwnProfile(accessToken: string): Promise<z.infer<typeof profileSchema> | null> {
  const configured = process.env.API_BASE_URL;
  if (!configured) return null;
  try {
    const url = new URL(configured);
    if ((url.protocol !== "https:" && !(url.protocol === "http:" && ["localhost", "127.0.0.1"].includes(url.hostname))) || url.username || url.password || url.pathname !== "/" || url.search || url.hash) return null;
    const response = await fetch(new URL("/api/v1/profile", url.origin), {
      headers: { Authorization: `Bearer ${accessToken}` }, cache: "no-store", signal: AbortSignal.timeout(5000),
    });
    if (!response.ok) return null;
    const parsed = profileSchema.safeParse(await response.json());
    return parsed.success ? parsed.data : null;
  } catch {
    return null;
  }
}

export default async function DashboardPage() {
  const auth = await serverAuth();
  if (!auth) redirect("/login?next=/dashboard");
  const { data: claims, error: claimsError } = await auth.auth.getClaims();
  if (claimsError || !claims?.claims) redirect("/login?next=/dashboard");
  const { data: userData, error: userError } = await auth.auth.getUser();
  if (userError || !userData.user) redirect("/login?next=/dashboard");
  if (!userData.user.email_confirmed_at) redirect("/verify-email");
  const { data: sessionData } = await auth.auth.getSession();
  const profile = sessionData.session?.access_token ? await loadOwnProfile(sessionData.session.access_token) : null;

  return <main id="main-content" className="dashboard-page">
    <div className="container dashboard-shell">
      <div className="dashboard-heading"><div><span className="eyebrow">Account overview</span><h1>Your dashboard</h1><p>Signed in as {userData.user.email}</p></div><LogoutButton /></div>
      {profile ? <section className="dashboard-panel" aria-label="Your profile">
        <h2>Profile</h2><dl><div><dt>Full name</dt><dd>{profile.full_name || "No name provided"}</dd></div><div><dt>Email</dt><dd>{profile.email}</dd></div><div><dt>Role</dt><dd>{profile.role}</dd></div></dl>
      </section> : <section className="dashboard-panel dashboard-error" role="status">
        <h2>Profile unavailable</h2><p>The profile API is not configured or could not be reached. Your account session is active; refresh after the service is ready.</p>
      </section>}
      <section className="dashboard-panel" aria-label="Projects"><h2>My projects</h2><p>No project data is available yet. Project creation and training are separate planned features.</p></section>
    </div>
  </main>;
}
