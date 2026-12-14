import { notFound } from "next/navigation";
import type { Profile } from "@/lib/dashboard/types";
import { requireDashboardIdentity, serverDashboardGet } from "@/lib/dashboard/server-api";

export default async function AdminPage() {
  const identity = await requireDashboardIdentity();
  const profile = await serverDashboardGet<Profile>("/api/v1/profile", identity.accessToken);
  if (profile?.role !== "admin") notFound();
  return <div><span className="eyebrow">Admin</span><h1>Administration is pending</h1><p className="app-muted">No admin controls are available in this stage.</p></div>;
}
