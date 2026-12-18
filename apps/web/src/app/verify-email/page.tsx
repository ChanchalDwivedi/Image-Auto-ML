import { AuthShell } from "@/components/auth/auth-shell";
import { VerifyPanel } from "@/components/auth/verify-panel";

export const dynamic = "force-dynamic";

export default async function VerifyEmailPage({ searchParams }: { searchParams: Promise<{ state?: string }> }) {
  const query = await searchParams;
  return <AuthShell title="Verify your email" intro="Confirmation is required before normal account access." illustration="/illustrations/email-verification.svg"><VerifyPanel invalid={query.state === "invalid"} /></AuthShell>;
}
