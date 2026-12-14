"use client";

import { useState } from "react";
import Link from "next/link";
import { browserAuth } from "@/lib/auth/browser";
import { publicAuthConfig } from "@/lib/auth/config";
import { safeNextPath } from "@/lib/auth/redirect";
import { AuthMessage } from "./auth-shell";

export function GoogleButton({ next = "/dashboard", consentGranted }: { next?: string; consentGranted?: boolean }) {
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
    {consentGranted === false && <p className="auth-help">Acknowledge the Terms and Privacy drafts above to continue with Google.</p>}
    <button className="auth-google" type="button" disabled={!config || busy || !acknowledged} onClick={startGoogle}>
      {busy ? "Opening Google…" : "Continue with Google"}
    </button>
    {error && <AuthMessage error>Google sign-in could not start. Please try again.</AuthMessage>}
  </>;
}
