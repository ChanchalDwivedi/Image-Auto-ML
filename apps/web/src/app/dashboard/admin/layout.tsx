import { notFound } from "next/navigation";
import type { Profile } from "@/lib/dashboard/types";
import { requireDashboardIdentity, serverDashboardGet } from "@/lib/dashboard/server-api";

export default async function AdminAreaLayout({ children }: { children: React.ReactNode }) {
  const identity = await requireDashboardIdentity();
  const profile = await serverDashboardGet<Profile>("/api/v1/profile", identity.accessToken);
  if (profile?.role !== "admin") notFound();
  return children;
}
