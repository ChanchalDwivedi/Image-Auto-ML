"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import Link from "next/link";
import { browserAuth } from "@/lib/auth/browser";
import { publicAuthConfig } from "@/lib/auth/config";
import { emailSchema, maskEmail } from "@/lib/auth/validation";
import { AuthMessage, AuthUnavailable } from "./auth-shell";

function pendingEmail() {
  try { return sessionStorage.getItem("image-automl-pending-email") ?? ""; } catch { return ""; }
}

export function VerifyPanel({ invalid = false }: { invalid?: boolean }) {
  const config = publicAuthConfig();
  const stored = useSyncExternalStore(() => () => {}, pendingEmail, () => "");
  const [entered, setEntered] = useState("");
  const [waiting, setWaiting] = useState(false);
  const [sending, setSending] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [state, setState] = useState<"idle" | "sent" | "error">("idle");
  const email = stored || entered;
  useEffect(() => () => { if (timer.current) clearTimeout(timer.current); }, []);

  async function resend() {
    const parsed = emailSchema.safeParse(email);
    const auth = browserAuth();
    if (!parsed.success || !config || !auth || waiting || sending) { setState("error"); return; }
    setState("idle");
    setSending(true);
    try {
      const callback = new URL("/auth/callback", config.siteOrigin);
      callback.searchParams.set("type", "email");
      callback.searchParams.set("next", "/dashboard");
      const { error } = await auth.auth.resend({ type: "signup", email: parsed.data, options: { emailRedirectTo: callback.toString() } });
      if (error) { setState("error"); return; }
      setWaiting(true);
      timer.current = setTimeout(() => setWaiting(false), 60_000);
      setState("sent");
    } catch { setState("error"); }
    finally { setSending(false); }
  }

  return <div className="auth-form">
    {!config && <AuthUnavailable />}
    {invalid && <AuthMessage error>This verification link is invalid, expired, or already used. Request another link.</AuthMessage>}
    <p>Check {email ? <strong>{maskEmail(email)}</strong> : "your inbox"} for a confirmation link. Normal account access begins after verification.</p>
    {!stored && <div className="auth-field">
      <label htmlFor="verify-email">Email for a new link</label>
      <input id="verify-email" type="email" inputMode="email" autoComplete="email" value={entered} onChange={(event) => setEntered(event.target.value)} />
    </div>}
    <button className="auth-submit" type="button" disabled={!config || waiting || sending} onClick={resend}>{waiting ? "Please wait before resending" : sending ? "Requesting…" : "Resend verification email"}</button>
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
