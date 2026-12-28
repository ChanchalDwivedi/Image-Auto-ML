"use client";

import { useState } from "react";
import { browserAuth, clearPrivateBrowserCaches } from "@/lib/auth/browser";
import { AuthMessage } from "./auth-shell";

export function LogoutButton() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);

  async function logout() {
    const auth = browserAuth();
    if (!auth || busy) return;
    setBusy(true);
    setError(false);
    try {
      await fetch("/api/auth/audit-logout", { method: "POST", credentials: "same-origin", cache: "no-store" });
      const { error: authError } = await auth.auth.signOut({ scope: "local" });
      await clearPrivateBrowserCaches();
      try { sessionStorage.removeItem("image-automl-pending-email"); } catch { /* Optional state. */ }
      if (authError) { setError(true); return; }
      window.location.assign("/login");
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  }

  return <>
    <button className="auth-logout" type="button" disabled={busy} onClick={logout}>{busy ? "Signing out…" : "Sign out"}</button>
    {error && <AuthMessage error>Sign-out could not be confirmed. Please retry.</AuthMessage>}
  </>;
}
