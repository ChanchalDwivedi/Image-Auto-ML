"use client";

import { useState } from "react";
import Link from "next/link";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { publicAuthConfig } from "@/lib/auth/config";
import { safeNextPath } from "@/lib/auth/redirect";
import { loginSchema } from "@/lib/auth/validation";
import { AuthMessage, AuthUnavailable } from "./auth-shell";
import { GoogleButton } from "./google-button";
import { PasswordInput } from "./password-input";
import { TurnstileWidget } from "./turnstile-widget";

type Fields = z.infer<typeof loginSchema>;

export function LoginForm({ next }: { next: string }) {
  const config = publicAuthConfig();
  const [error, setError] = useState(false);
  const [pending, setPending] = useState(false);
  const [limited, setLimited] = useState(false);
  const [captchaToken, setCaptchaToken] = useState<string | null>(null);
  const [captchaResetKey, setCaptchaResetKey] = useState(0);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<Fields>({
    resolver: zodResolver(loginSchema), defaultValues: { email: "", password: "" },
  });

  async function submit(values: Fields) {
    if (pending) return;
    if (!config || !captchaToken) return;
    setPending(true);
    setError(false);
    setLimited(false);
    try {
      const response = await fetch("/api/auth/login", {
        method: "POST", headers: { "Content-Type": "application/json" },
        credentials: "same-origin", body: JSON.stringify({ ...values, captchaToken }), cache: "no-store",
      });
      if (response.status === 429) { setLimited(true); return; }
      if (!response.ok) { setError(true); return; }
      window.dispatchEvent(new CustomEvent("viora:event", { detail: { name: "Login success", priority: 4, durationMs: 3200 } }));
      // Force a fresh server request after the SSR auth cookies are written.
      // A client transition here could render the dashboard with the pre-login
      // request cookie and trigger the protected-route redirect loop.
      window.location.assign(safeNextPath(next));
    } catch {
      setError(true);
    } finally {
      setCaptchaToken(null);
      setCaptchaResetKey((key) => key + 1);
      setPending(false);
    }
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
      {error && <AuthMessage error>We couldn’t sign you in with those details. Check your email and password, use Google if you registered with Google, or reset your password.</AuthMessage>}
      {limited && <AuthMessage error>Too many sign-in attempts. Please wait 15 minutes before trying again.</AuthMessage>}
      <TurnstileWidget resetKey={captchaResetKey} onToken={setCaptchaToken} />
      <button className="auth-submit" type="submit" disabled={!config || !captchaToken || isSubmitting || pending}>{isSubmitting || pending ? "Signing in…" : "Log in"}</button>
    </form>
    <div className="auth-divider">or</div>
    <GoogleButton next={next} />
    <p className="auth-switch">New here? <Link href="/register">Create an account</Link></p>
  </>;
}
