"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";
import { browserAuth, clearPrivateBrowserCaches } from "@/lib/auth/browser";
import { passwordStrength, resetSchema } from "@/lib/auth/validation";
import { AuthMessage } from "./auth-shell";
import { PasswordInput } from "./password-input";

type Fields = z.infer<typeof resetSchema>;

export function ResetForm() {
  const router = useRouter();
  const [result, setResult] = useState<"idle" | "error" | "partial">("idle");
  const [pending, setPending] = useState(false);
  const { register, handleSubmit, control, formState: { errors, isSubmitting } } = useForm<Fields>({
    resolver: zodResolver(resetSchema), defaultValues: { password: "", confirmPassword: "" },
  });
  const password = useWatch({ control, name: "password" }) ?? "";
  const strength = passwordStrength(password);

  async function submit(values: Fields) {
    if (pending) return;
    const auth = browserAuth();
    if (!auth) return;
    setPending(true);
    setResult("idle");
    try {
      const { error } = await auth.auth.updateUser({ password: values.password });
      if (error) { setResult("error"); return; }
      // Global sign-out revokes refresh tokens; issued access JWTs expire on their own schedule.
      const { error: signOutError } = await auth.auth.signOut({ scope: "global" });
      if (signOutError) {
        await auth.auth.signOut({ scope: "local" });
        setResult("partial");
        return;
      }
      await clearPrivateBrowserCaches();
      window.dispatchEvent(new CustomEvent("viora:event", { detail: { name: "Password reset", priority: 4, durationMs: 3200 } }));
      router.replace("/login?state=reset-complete");
      router.refresh();
    } catch {
      setResult("error");
    } finally { setPending(false); }
  }

  return <form className="auth-form" onSubmit={handleSubmit(submit)} noValidate>
    <PasswordInput id="reset-password" label="New password" autoComplete="new-password" {...register("password")} error={errors.password?.message} />
    <div className="password-strength" aria-live="polite"><span className={`strength-meter strength-${strength}`} aria-hidden="true" />{password ? `${strength} strength estimate` : "Password strength"}</div>
    <p className="auth-help">Use at least 12 characters. Long passphrases and password managers are welcome; passwords are never shortened here.</p>
    <PasswordInput id="reset-confirm" label="Confirm new password" autoComplete="new-password" {...register("confirmPassword")} error={errors.confirmPassword?.message} />
    {result === "error" && <AuthMessage error>Password reset could not be completed. Request a new link if this session expired.</AuthMessage>}
    {result === "partial" && <AuthMessage error>Your password changed, but other sessions could not be confirmed as revoked. Sign out on your other devices and try again.</AuthMessage>}
    <button className="auth-submit" type="submit" disabled={isSubmitting || pending}>{isSubmitting || pending ? "Updating…" : "Update password"}</button>
  </form>;
}
