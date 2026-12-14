import type { Profile } from "@/lib/dashboard/types";
import { requireDashboardIdentity, serverDashboardGet } from "@/lib/dashboard/server-api";
import { DashboardShell } from "@/components/dashboard/shell";
import "./dashboard.css";

export const dynamic = "force-dynamic";

export default async function DashboardLayout({ children }: { children: React.ReactNode }) {
  const identity = await requireDashboardIdentity();
  const profile = await serverDashboardGet<Profile>("/api/v1/profile", identity.accessToken);
  return <DashboardShell key={identity.userId} userId={identity.userId} email={identity.email} initialProfile={profile}>{children}</DashboardShell>;
}
