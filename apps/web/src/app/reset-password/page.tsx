import { cookies } from "next/headers";
import Link from "next/link";
import { AuthMessage, AuthShell, AuthUnavailable } from "@/components/auth/auth-shell";
import { ResetForm } from "@/components/auth/reset-form";
import { serverAuth } from "@/lib/auth/server";
import { recoveryCookieName, validRecoveryCookie } from "@/lib/auth/recovery-cookie";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

export default async function ResetPasswordPage({ searchParams }: { searchParams: Promise<{ state?: string }> }) {
  const query = await searchParams;
  const auth = await serverAuth();
  const cookieStore = await cookies();
  const { data, error } = auth ? await auth.auth.getUser() : { data: { user: null }, error: null };
  const allowed = query.state !== "invalid" && !!data.user && !error && validRecoveryCookie(cookieStore.get(recoveryCookieName)?.value, data.user.id);
  return <AuthShell title="Choose a new password" intro="Use the recovery link from your email to open this form." illustration="/illustrations/forgot-password.svg">
    {!auth ? <AuthUnavailable /> : allowed ? <ResetForm /> : <>
      <AuthMessage error>This recovery link is invalid, expired, or already used. Request a new link.</AuthMessage>
      <p className="auth-switch"><Link href="/forgot-password">Request another link</Link></p>
    </>}
  </AuthShell>;
}
