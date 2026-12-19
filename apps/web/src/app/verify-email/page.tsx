import { cookies } from "next/headers";
import { serverAuth } from "@/lib/auth/server";
import { safeNextPath } from "@/lib/auth/redirect";
import { verifiedUserId, verificationCookieName } from "@/lib/auth/verification-cookie";
import { AuthShell } from "@/components/auth/auth-shell";
import { VerificationSuccess, VerifyPanel } from "@/components/auth/verify-panel";

export const dynamic = "force-dynamic";

export default async function VerifyEmailPage({ searchParams }: { searchParams: Promise<{ state?: string; next?: string }> }) {
  const query = await searchParams;
  const cookieStore = await cookies();
  const markerUserId = query.state === "verified" ? verifiedUserId(cookieStore.get(verificationCookieName)?.value) : null;
  const auth = markerUserId ? await serverAuth() : null;
  const user = auth ? await auth.auth.getUser() : null;
  const authenticated = !!user?.data.user && !user.error && user.data.user.id === markerUserId;
  return <AuthShell title={markerUserId ? "Email verified successfully!" : "Verify your email"} intro={markerUserId ? "Your email is confirmed. Continue when you are ready." : "Confirmation is required before normal account access."} illustration="/illustrations/email-verification.svg">
    {markerUserId ? <VerificationSuccess authenticated={authenticated} next={safeNextPath(query.next)} /> : <VerifyPanel invalid={query.state === "invalid"} />}
  </AuthShell>;
}
