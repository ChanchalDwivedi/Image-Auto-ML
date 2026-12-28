import { redirect } from "next/navigation";
import { AdminMfaGate } from "@/components/auth/admin-mfa-gate";
import { safeNextPath } from "@/lib/auth/redirect";
import type { AdminMfaAccessContext } from "@/lib/auth/admin-mfa";
import { requireDashboardIdentity, serverDashboardGet } from "@/lib/dashboard/server-api";

export const dynamic = "force-dynamic";

export default async function AdminMfaPage({ searchParams }: { searchParams: Promise<{ next?: string }> }) {
  const identity = await requireDashboardIdentity();
  const context = await serverDashboardGet<AdminMfaAccessContext>(
    "/api/v1/auth/access-context", identity.accessToken,
  );
  if (!context) redirect("/login?state=unavailable");
  if (!context.is_admin) redirect("/dashboard");
  const nextPath = safeNextPath((await searchParams).next);
  if (context.admin_access_ready) redirect(nextPath);
  return <AdminMfaGate nextPath={nextPath} hasVerifiedTotp={context.has_verified_totp} />;
}
