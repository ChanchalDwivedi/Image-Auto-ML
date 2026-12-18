import { AuthShell } from "@/components/auth/auth-shell";
import { RegisterForm } from "@/components/auth/register-form";

export default function RegisterPage() {
  return <AuthShell title="Create your account" intro="Start with a verified email address. Training becomes available after account setup." illustration="/illustrations/registration.svg"><RegisterForm /></AuthShell>;
}
