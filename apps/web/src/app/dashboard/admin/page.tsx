import { notFound } from "next/navigation";
import type { Profile } from "@/lib/dashboard/types";
import { requireDashboardIdentity, serverDashboardGet } from "@/lib/dashboard/server-api";
import AdminOverview from "@/components/dashboard/admin-overview";

export default async function AdminPage() {
  const identity = await requireDashboardIdentity();
  const profile = await serverDashboardGet<Profile>("/api/v1/profile", identity.accessToken);
  if (profile?.role !== "admin") notFound();
  return <AdminOverview />;
}
