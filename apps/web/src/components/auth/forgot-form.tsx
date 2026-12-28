"use client";

import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { browserAuth } from "@/lib/auth/browser";
import { publicAuthConfig } from "@/lib/auth/config";
import { forgotSchema } from "@/lib/auth/validation";
import { AuthMessage, AuthUnavailable } from "./auth-shell";
import { TurnstileWidget } from "./turnstile-widget";

type Fields = z.infer<typeof forgotSchema>;

export function ForgotForm() {
  const config = publicAuthConfig();
  const [result, setResult] = useState<"idle" | "sent" | "error">("idle");
  const [pending, setPending] = useState(false);
  const [captchaToken, setCaptchaToken] = useState<string | null>(null);
  const [captchaResetKey, setCaptchaResetKey] = useState(0);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<Fields>({
    resolver: zodResolver(forgotSchema), defaultValues: { email: "" },
  });

  async function submit(values: Fields) {
    if (pending || !captchaToken) return;
    const auth = browserAuth();
    if (!auth || !config) return;
    setPending(true);
    setResult("idle");
    try {
      const callback = new URL("/auth/callback", config.siteOrigin);
      callback.searchParams.set("type", "recovery");
      const { error } = await auth.auth.resetPasswordForEmail(values.email, { redirectTo: callback.toString(), captchaToken });
      setResult(error ? "error" : "sent");
    } catch {
      setResult("error");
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
        <label htmlFor="forgot-email">Email</label>
        <input id="forgot-email" type="email" inputMode="email" autoComplete="email" {...register("email")} aria-invalid={!!errors.email} aria-describedby={errors.email ? "forgot-email-error" : undefined} />
        {errors.email && <p id="forgot-email-error" className="auth-field-error" role="alert">{errors.email.message}</p>}
      </div>
      {result === "sent" && <AuthMessage>If this address has an eligible account, a reset link may arrive. Check your inbox and spam folder.</AuthMessage>}
      {result === "error" && <AuthMessage error>The request could not be completed. Try again later.</AuthMessage>}
      <TurnstileWidget resetKey={captchaResetKey} onToken={setCaptchaToken} />
      <button className="auth-submit" type="submit" disabled={!config || !captchaToken || isSubmitting || pending}>{isSubmitting || pending ? "Checking…" : "Request reset link"}</button>
    </form>
  </>;
}
