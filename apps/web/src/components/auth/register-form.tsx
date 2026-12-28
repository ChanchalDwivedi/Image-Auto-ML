"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { browserAuth } from "@/lib/auth/browser";
import { publicAuthConfig } from "@/lib/auth/config";
import { passwordStrength, registerSchema } from "@/lib/auth/validation";
import { AuthMessage, AuthUnavailable } from "./auth-shell";
import { GoogleButton } from "./google-button";
import { PasswordInput } from "./password-input";
import { TurnstileWidget } from "./turnstile-widget";

type Fields = z.infer<typeof registerSchema>;

export function RegisterForm() {
  const config = publicAuthConfig();
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [captchaToken, setCaptchaToken] = useState<string | null>(null);
  const [captchaResetKey, setCaptchaResetKey] = useState(0);
  const { register, handleSubmit, control, formState: { errors, isSubmitting } } = useForm<Fields>({
    resolver: zodResolver(registerSchema),
    defaultValues: { fullName: "", email: "", password: "", confirmPassword: "", termsAccepted: false },
  });
  const password = useWatch({ control, name: "password" }) ?? "";
  const termsAccepted = useWatch({ control, name: "termsAccepted" }) ?? false;
  const strength = passwordStrength(password);

  async function submit(values: Fields) {
    if (pending || !captchaToken) return;
    const auth = browserAuth();
    if (!auth || !config) return;
    setPending(true);
    setError(null);
    try {
      const callback = new URL("/auth/callback", config.siteOrigin);
      callback.searchParams.set("type", "email");
      callback.searchParams.set("next", "/dashboard");
      const { error: authError } = await auth.auth.signUp({
        email: values.email,
        password: values.password,
        options: { data: { full_name: values.fullName }, emailRedirectTo: callback.toString(), captchaToken },
      });
      if (authError) {
        setError("Registration could not be started. Please try again later.");
        return;
      }
      try { sessionStorage.setItem("image-automl-pending-email", values.email); } catch { /* Storage may be blocked. */ }
      window.dispatchEvent(new CustomEvent("viora:event", { detail: { name: "Registration success", priority: 4, durationMs: 3200 } }));
      router.push("/verify-email");
    } catch {
      setError("Registration could not be started. Please try again later.");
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
        <label htmlFor="register-name">Full name</label>
        <input id="register-name" autoComplete="name" {...register("fullName")} aria-invalid={!!errors.fullName} aria-describedby={errors.fullName ? "register-name-error" : undefined} />
        {errors.fullName && <p id="register-name-error" className="auth-field-error" role="alert">{errors.fullName.message}</p>}
      </div>
      <div className="auth-field">
        <label htmlFor="register-email">Email</label>
        <input id="register-email" type="email" inputMode="email" autoComplete="email" {...register("email")} aria-invalid={!!errors.email} aria-describedby={errors.email ? "register-email-error" : undefined} />
        {errors.email && <p id="register-email-error" className="auth-field-error" role="alert">{errors.email.message}</p>}
      </div>
      <PasswordInput id="register-password" label="Password" autoComplete="new-password" {...register("password")} error={errors.password?.message} />
      <div className="password-strength" aria-live="polite">
        <span className={`strength-meter strength-${strength}`} aria-hidden="true" />
        <span>{password ? `${strength[0].toUpperCase()}${strength.slice(1)} strength estimate` : "Password strength"}</span>
      </div>
      <ul className="password-checklist" aria-label="Password guidance">
        <li className={password.length >= 12 ? "met" : ""}>At least 12 characters</li>
        <li className={password.length >= 20 ? "met" : ""}>Long passphrase encouraged</li>
        <li>Password managers are welcome; passwords are never shortened here.</li>
      </ul>
      <PasswordInput id="register-confirm" label="Confirm password" autoComplete="new-password" {...register("confirmPassword")} error={errors.confirmPassword?.message} />
      <div className="auth-consent">
        <input id="register-terms" type="checkbox" {...register("termsAccepted")} aria-invalid={!!errors.termsAccepted} aria-describedby={errors.termsAccepted ? "register-terms-error" : undefined} />
        <label htmlFor="register-terms">I acknowledge the <Link href="/terms">Terms draft</Link> and <Link href="/privacy">Privacy draft</Link>.</label>
      </div>
      {errors.termsAccepted && <p id="register-terms-error" className="auth-field-error" role="alert">{errors.termsAccepted.message}</p>}
      {error && <AuthMessage error>{error}</AuthMessage>}
      <TurnstileWidget resetKey={captchaResetKey} onToken={setCaptchaToken} />
      <button className="auth-submit" type="submit" disabled={!config || !captchaToken || isSubmitting || pending}>{isSubmitting || pending ? "Creating account…" : "Create account"}</button>
    </form>
    <div className="auth-divider">or</div>
    <GoogleButton consentGranted={termsAccepted} intent="signup" />
    <p className="auth-switch">Already registered? <Link href="/login">Log in</Link></p>
  </>;
}
