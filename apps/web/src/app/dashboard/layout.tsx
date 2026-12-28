import { redirect } from "next/navigation";
import { requiresAdminMfa } from "@/lib/auth/admin-mfa";
import type { Profile } from "@/lib/dashboard/types";
import { requireDashboardIdentity, serverDashboardGet } from "@/lib/dashboard/server-api";
import { DashboardShell } from "@/components/dashboard/shell";
import "./dashboard.css";

export const dynamic = "force-dynamic";

export default async function DashboardLayout({ children }: { children: React.ReactNode }) {
  const identity = await requireDashboardIdentity();
  const context = await serverDashboardGet<import("@/lib/auth/admin-mfa").AdminMfaAccessContext>(
    "/api/v1/auth/access-context", identity.accessToken,
  );
  if (!context) redirect("/login?state=unavailable");
  if (requiresAdminMfa(context)) redirect("/mfa?next=%2Fdashboard");
  const profile = await serverDashboardGet<Profile>("/api/v1/profile", identity.accessToken);
  return <DashboardShell key={identity.userId} userId={identity.userId} email={identity.email} initialProfile={profile}>{children}</DashboardShell>;
}
