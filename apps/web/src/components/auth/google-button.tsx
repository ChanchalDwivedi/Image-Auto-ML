"use client";

import { useState } from "react";
import Link from "next/link";
import { browserAuth } from "@/lib/auth/browser";
import { publicAuthConfig } from "@/lib/auth/config";
import { safeNextPath } from "@/lib/auth/redirect";
import { AuthMessage } from "./auth-shell";

export function GoogleButton({ next = "/dashboard", consentGranted, intent = "login" }: { next?: string; consentGranted?: boolean; intent?: "login" | "signup" }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const [ownConsent, setOwnConsent] = useState(false);
  const config = publicAuthConfig();
  const acknowledged = consentGranted ?? ownConsent;

  async function startGoogle() {
    const auth = browserAuth();
    if (!auth || !config || busy || !acknowledged) return;
    setBusy(true);
    setError(false);
    try {
      const callback = new URL("/auth/callback", config.siteOrigin);
      callback.searchParams.set("next", safeNextPath(next));
      // Provider defaults request only basic identity; no extra scopes are added.
      const { error: authError } = await auth.auth.signInWithOAuth({ provider: "google", options: { redirectTo: callback.toString() } });
      if (authError) setError(true);
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  }

  return <>
    {consentGranted === undefined && <div className="auth-consent">
      <input id="google-terms" type="checkbox" checked={ownConsent} onChange={(event) => setOwnConsent(event.target.checked)} />
      <label htmlFor="google-terms">I acknowledge the <Link href="/terms">Terms draft</Link> and <Link href="/privacy">Privacy draft</Link> before Google sign-in.</label>
    </div>}
    <span className={`auth-google-tooltip${consentGranted === false ? " is-blocked" : ""}`} data-tooltip="Acknowledge the Terms and Privacy drafts above to continue with Google.">
    <button className="auth-google" type="button" disabled={!config || busy || !acknowledged} onClick={startGoogle}>
      <svg className="google-mark" viewBox="0 0 48 48" aria-hidden="true"><path fill="#4285F4" d="M43.6 24.5c0-1.4-.1-2.8-.4-4.1H24v7.8h11a9.4 9.4 0 0 1-4.1 6.2v5.1h6.7c3.9-3.6 6-8.8 6-15Z"/><path fill="#34A853" d="M24 44c5.5 0 10.2-1.8 13.6-4.9l-6.7-5.1c-1.9 1.3-4.2 2.1-6.9 2.1-5.3 0-9.8-3.6-11.4-8.4H5.7V33A20 20 0 0 0 24 44Z"/><path fill="#FBBC05" d="M12.6 27.7a12 12 0 0 1 0-7.4v-5.3H5.7a20 20 0 0 0 0 18Z"/><path fill="#EA4335" d="M24 12c3 0 5.7 1 7.8 3l5.9-5.9A19.7 19.7 0 0 0 24 4 20 20 0 0 0 5.7 15l6.9 5.3C14.2 15.6 18.7 12 24 12Z"/></svg>
      <span>{busy ? "Opening Google…" : intent === "signup" ? "Sign up with Google" : "Login with Google"}</span>
    </button>
    </span>
    {error && <AuthMessage error>Google sign-in could not start. Please try again.</AuthMessage>}
  </>;
}
