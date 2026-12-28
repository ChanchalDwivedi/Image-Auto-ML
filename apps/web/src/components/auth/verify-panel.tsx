"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { browserAuth } from "@/lib/auth/browser";
import { publicAuthConfig } from "@/lib/auth/config";
import { emailSchema, maskEmail } from "@/lib/auth/validation";
import { AuthMessage, AuthUnavailable } from "./auth-shell";
import { TurnstileWidget } from "./turnstile-widget";

function pendingEmail() {
  try { return sessionStorage.getItem("image-automl-pending-email") ?? ""; } catch { return ""; }
}

export function VerifyPanel({ invalid = false }: { invalid?: boolean }) {
  const config = publicAuthConfig();
  const router = useRouter();
  const stored = useSyncExternalStore(() => () => {}, pendingEmail, () => "");
  const [entered, setEntered] = useState("");
  const [waiting, setWaiting] = useState(false);
  const [sending, setSending] = useState(false);
  const [captchaToken, setCaptchaToken] = useState<string | null>(null);
  const [captchaResetKey, setCaptchaResetKey] = useState(0);
  const [code, setCode] = useState("");
  const [verifying, setVerifying] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [state, setState] = useState<"idle" | "sent" | "error">("idle");
  const email = stored || entered;
  useEffect(() => () => { if (timer.current) clearTimeout(timer.current); }, []);

  async function resend() {
    const parsed = emailSchema.safeParse(email);
    const auth = browserAuth();
    if (!parsed.success || !config || !auth || waiting || sending || !captchaToken) { setState("error"); return; }
    setState("idle");
    setSending(true);
    try {
      const callback = new URL("/auth/callback", config.siteOrigin);
      callback.searchParams.set("type", "email");
      callback.searchParams.set("next", "/dashboard");
      const { error } = await auth.auth.resend({ type: "signup", email: parsed.data, options: { emailRedirectTo: callback.toString(), captchaToken } });
      if (error) { setState("error"); return; }
      setWaiting(true);
      timer.current = setTimeout(() => setWaiting(false), 60_000);
      setState("sent");
    } catch { setState("error"); }
    finally {
      setCaptchaToken(null);
      setCaptchaResetKey((key) => key + 1);
      setSending(false);
    }
  }

  async function verifyCode(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const parsed = emailSchema.safeParse(email);
    const auth = browserAuth();
    if (!parsed.success || !auth || code.trim().length !== 6 || verifying) { setState("error"); return; }
    setVerifying(true);
    setState("idle");
    try {
      const { error } = await auth.auth.verifyOtp({ email: parsed.data, token: code.trim(), type: "signup" });
      if (error) { setState("error"); return; }
      await auth.auth.signOut({ scope: "local" });
      try { sessionStorage.removeItem("image-automl-pending-email"); } catch { /* Optional local display state. */ }
      router.replace("/login?state=verified");
    } catch { setState("error"); }
    finally { setVerifying(false); }
  }

  return <div className="auth-form">
    {!config && <AuthUnavailable />}
    {invalid && <AuthMessage error>This verification link is invalid, expired, or already used. Request another link.</AuthMessage>}
    <p>Enter the six-digit confirmation code sent to {email ? <strong>{maskEmail(email)}</strong> : "your email"}. You only need to do this once.</p>
    {!stored && <div className="auth-field">
      <label htmlFor="verify-email">Email for a new link</label>
      <input id="verify-email" type="email" inputMode="email" autoComplete="email" value={entered} onChange={(event) => setEntered(event.target.value)} />
    </div>}
    <form className="auth-verify-code" onSubmit={verifyCode}>
      <div className="auth-field"><label htmlFor="verify-code">Confirmation code</label><input id="verify-code" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} value={code} onChange={(event) => setCode(event.target.value.replace(/\D/g, "").slice(0, 6))} /></div>
      <button className="auth-submit" type="submit" disabled={!config || verifying || code.length !== 6}>{verifying ? "Verifying…" : "Verify email"}</button>
    </form>
    <TurnstileWidget resetKey={captchaResetKey} onToken={setCaptchaToken} />
    <button className="auth-submit auth-resend" type="button" disabled={!config || !captchaToken || waiting || sending} onClick={resend}>{waiting ? "Please wait before resending" : sending ? "Requesting…" : "Resend verification code"}</button>
    {state === "sent" && <AuthMessage>If this address is eligible, a new link may arrive. Please wait at least a minute before retrying.</AuthMessage>}
    {state === "error" && <AuthMessage error>Enter a valid email or try again later. A new link could not be confirmed.</AuthMessage>}
    <p className="auth-switch"><Link href="/login">Return to login</Link></p>
  </div>;
}

export function VerificationSuccess({ authenticated, next }: { authenticated: boolean; next: string }) {
  useEffect(() => {
    window.dispatchEvent(new CustomEvent("viora:event", { detail: { name: "Email verified", priority: 4, durationMs: 3200 } }));
  }, []);
  const destination = authenticated ? next : `/login?next=${encodeURIComponent(next)}`;
  return <div className="auth-form verification-success">
    <AuthMessage>Email verified successfully!</AuthMessage>
    <p>{authenticated ? "Your verified session is ready." : "Your email is confirmed. Sign in to continue to your account."}</p>
    <Link className="auth-submit auth-submit-link" href={destination}>{authenticated ? "Continue to Dashboard" : "Continue to Login"}</Link>
  </div>;
}
