import Link from "next/link";
import { AuthShell } from "@/components/auth/auth-shell";
import { ForgotForm } from "@/components/auth/forgot-form";

export default function ForgotPasswordPage() {
  return <AuthShell variant="compact" title="Reset your password" intro="We’ll send a secure reset link to your email." illustration="/illustrations/forgot-password.svg">
    <ForgotForm />
    <p className="auth-switch"><Link href="/login">Return to login</Link></p>
  </AuthShell>;
}
