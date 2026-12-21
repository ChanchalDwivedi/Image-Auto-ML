"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { browserAuth } from "@/lib/auth/browser";
import { publicAuthConfig } from "@/lib/auth/config";
import { safeNextPath } from "@/lib/auth/redirect";
import { loginSchema } from "@/lib/auth/validation";
import { AuthMessage, AuthUnavailable } from "./auth-shell";
import { GoogleButton } from "./google-button";
import { PasswordInput } from "./password-input";

type Fields = z.infer<typeof loginSchema>;

export function LoginForm({ next }: { next: string }) {
  const config = publicAuthConfig();
  const router = useRouter();
  const [error, setError] = useState(false);
  const [pending, setPending] = useState(false);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<Fields>({
    resolver: zodResolver(loginSchema), defaultValues: { email: "", password: "" },
  });

  async function submit(values: Fields) {
    if (pending) return;
    const auth = browserAuth();
    if (!auth) return;
    setPending(true);
    setError(false);
    try {
      const { error: authError } = await auth.auth.signInWithPassword(values);
      if (authError) { setError(true); return; }
      const { data, error: userError } = await auth.auth.getUser();
      if (userError || !data.user?.email_confirmed_at) {
        await auth.auth.signOut({ scope: "local" });
        try { sessionStorage.setItem("image-automl-pending-email", values.email); } catch { /* Optional display only. */ }
        router.push("/verify-email");
        return;
      }
      window.dispatchEvent(new CustomEvent("viora:event", { detail: { name: "Login success", priority: 4, durationMs: 3200 } }));
      router.replace(safeNextPath(next));
      router.refresh();
    } catch {
      setError(true);
    } finally { setPending(false); }
  }

  return <>
    {!config && <AuthUnavailable />}
    <form className="auth-form" onSubmit={handleSubmit(submit)} noValidate>
      <div className="auth-field">
        <label htmlFor="login-email">Email</label>
        <input id="login-email" type="email" inputMode="email" autoComplete="email" {...register("email")} aria-invalid={!!errors.email} aria-describedby={errors.email ? "login-email-error" : undefined} />
        {errors.email && <p id="login-email-error" className="auth-field-error" role="alert">{errors.email.message}</p>}
      </div>
      <PasswordInput id="login-password" label="Password" autoComplete="current-password" {...register("password")} error={errors.password?.message} />
      <p className="auth-forgot"><Link href="/forgot-password">Forgot password?</Link></p>
      {error && <AuthMessage error>Unable to sign in. Check your details or try again.</AuthMessage>}
      <button className="auth-submit" type="submit" disabled={!config || isSubmitting || pending}>{isSubmitting || pending ? "Signing in…" : "Log in"}</button>
    </form>
    <div className="auth-divider">or</div>
    <GoogleButton next={next} />
    <p className="auth-switch">New here? <Link href="/register">Create an account</Link></p>
  </>;
}
