import Link from "next/link";
import { AuthShell } from "@/components/auth/auth-shell";
import { ForgotForm } from "@/components/auth/forgot-form";

export default function ForgotPasswordPage() {
  return <AuthShell title="Reset your password" intro="Enter your email address to request a single-use recovery link." illustration="/illustrations/forgot-password.svg">
    <ForgotForm />
    <p className="auth-switch"><Link href="/login">Return to login</Link></p>
  </AuthShell>;
}
