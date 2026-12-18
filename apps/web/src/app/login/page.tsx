import { AuthMessage, AuthShell } from "@/components/auth/auth-shell";
import { LoginForm } from "@/components/auth/login-form";
import { safeNextPath } from "@/lib/auth/redirect";

export const dynamic = "force-dynamic";

export default async function LoginPage({ searchParams }: { searchParams: Promise<{ next?: string; state?: string }> }) {
  const query = await searchParams;
  return <AuthShell title="Welcome back" intro="Sign in to access your verified account." illustration="/illustrations/login.svg">
    {query.state === "oauth-error" && <AuthMessage error>Google sign-in was cancelled or could not be completed.</AuthMessage>}
    {query.state === "verified" && <AuthMessage>Email confirmed. Sign in to continue.</AuthMessage>}
    {query.state === "reset-complete" && <AuthMessage>Your password was updated. Sign in again.</AuthMessage>}
    <LoginForm next={safeNextPath(query.next)} />
  </AuthShell>;
}
