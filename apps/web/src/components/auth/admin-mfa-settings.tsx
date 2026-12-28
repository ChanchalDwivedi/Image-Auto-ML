"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Image from "next/image";
import { browserAuth } from "@/lib/auth/browser";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import type { AdminMfaAccessContext } from "@/lib/auth/admin-mfa";

type Factor = { id: string; factor_type: string; status: string; friendly_name?: string | null };
type Enrollment = { id: string; qrCode: string; secret: string };

export function AdminMfaSettings() {
  const router = useRouter();
  const [isAdmin, setIsAdmin] = useState(false);
  const [factors, setFactors] = useState<Factor[]>([]);
  const [enrollment, setEnrollment] = useState<Enrollment | null>(null);
  const [showManualKey, setShowManualKey] = useState(false);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function loadFactors() {
    const auth = browserAuth();
    if (!auth) throw new Error("auth unavailable");
    const { data, error: factorError } = await auth.auth.mfa.listFactors();
    if (factorError) throw factorError;
    const all = (data.all ?? []).filter((factor) => factor.factor_type === "totp") as Factor[];
    for (const pending of all.filter((factor) => factor.status !== "verified")) {
      const removed = await auth.auth.mfa.unenroll({ factorId: pending.id });
      if (removed.error) throw removed.error;
    }
    setFactors(all.filter((factor) => factor.status === "verified"));
  }

  useEffect(() => {
    let active = true;
    async function initialize() {
      try {
        const context = await dashboardRequest<AdminMfaAccessContext>("auth/access-context");
        if (!active) return;
        if (!context.is_admin) { setLoaded(true); return; }
        if (!context.admin_access_ready) { setError("Administrator MFA is required. Sign in again to complete verification."); setLoaded(true); return; }
        setIsAdmin(true);
        await loadFactors();
      } catch {
        if (active) setError("Authenticator settings are unavailable right now.");
      } finally { if (active) setLoaded(true); }
    }
    void initialize();
    return () => { active = false; };
  }, []);

  async function beginBackupEnrollment() {
    const auth = browserAuth();
    if (!auth || busy) return;
    setBusy(true); setError(""); setMessage("");
    try {
      const assurance = await auth.auth.mfa.getAuthenticatorAssuranceLevel();
      if (assurance.error || assurance.data.currentLevel !== "aal2") throw new Error("AAL2 required");
      const { data, error: enrollError } = await auth.auth.mfa.enroll({
        factorType: "totp", friendlyName: "Backup administrator authenticator",
      });
      if (enrollError || data.type !== "totp") throw new Error("enrollment failed");
      setEnrollment({ id: data.id, qrCode: data.totp.qr_code, secret: data.totp.secret });
    } catch {
      setError("A second authenticator could not be added. Verify your current authenticator and try again.");
    } finally { setBusy(false); }
  }

  async function verifyBackup() {
    const auth = browserAuth();
    if (!auth || !enrollment || busy || !/^\d{6}$/.test(code)) return;
    setBusy(true); setError(""); setMessage("");
    try {
      const assurance = await auth.auth.mfa.getAuthenticatorAssuranceLevel();
      if (assurance.error || assurance.data.currentLevel !== "aal2") throw new Error("AAL2 required");
      const challenge = await auth.auth.mfa.challenge({ factorId: enrollment.id });
      if (challenge.error) throw new Error("challenge failed");
      const result = await auth.auth.mfa.verify({ factorId: enrollment.id, challengeId: challenge.data.id, code });
      if (result.error) throw new Error("verify failed");
      await auth.auth.refreshSession();
      setEnrollment(null); setCode(""); setMessage("Backup authenticator verified.");
      await loadFactors();
      router.refresh();
    } catch {
      setError("That code could not be verified. Check the six-digit code and try again.");
    } finally { setBusy(false); }
  }

  async function removeFactor(factor: Factor) {
    const auth = browserAuth();
    if (!auth || busy || factors.length <= 1) return;
    if (!window.confirm("Remove this authenticator? You will need to sign in again with another verified authenticator.")) return;
    setBusy(true); setError(""); setMessage("");
    try {
      const assurance = await auth.auth.mfa.getAuthenticatorAssuranceLevel();
      if (assurance.error || assurance.data.currentLevel !== "aal2") throw new Error("AAL2 required");
      const result = await auth.auth.mfa.unenroll({ factorId: factor.id });
      if (result.error) throw new Error("remove failed");
      // Do not keep using the potentially stale AAL2 token after factor changes.
      await auth.auth.signOut({ scope: "local" });
      router.replace("/login?state=mfa-updated");
      router.refresh();
    } catch {
      setError("The authenticator could not be removed. No factor was intentionally disabled.");
    } finally { setBusy(false); }
  }

  if (!loaded || !isAdmin) return null;
  return <section className="settings-section" aria-labelledby="admin-mfa-settings-title">
    <h2 id="admin-mfa-settings-title">Administrator authenticators</h2>
    <p>Keep a second TOTP authenticator available for account recovery. Factor changes require a verified administrator session.</p>
    {factors.map((factor) => <div className="admin-mfa-factor" key={factor.id}>
      <span>{factor.friendly_name || "TOTP authenticator"} <small>Verified</small></span>
      <button className="app-button app-button-danger" type="button" disabled={busy || factors.length <= 1} onClick={() => void removeFactor(factor)}>
        {factors.length <= 1 ? "Keep required factor" : "Remove"}
      </button>
    </div>)}
    {!enrollment ? <button className="app-button" type="button" disabled={busy} onClick={() => void beginBackupEnrollment()}>Add backup authenticator</button> : <div className="admin-mfa-enrollment">
      <p>Scan this QR code with a second authenticator app.</p>
      <Image className="admin-mfa-qr" src={enrollment.qrCode} alt="Backup TOTP authenticator setup QR code" width={210} height={210} unoptimized />
      <button className="admin-mfa-link" type="button" onClick={() => setShowManualKey((visible) => !visible)}>
        {showManualKey ? "Hide manual setup key" : "Can’t scan? Show manual setup key"}
      </button>
      {showManualKey ? <code className="admin-mfa-secret" aria-label="Manual TOTP setup key">{enrollment.secret}</code> : null}
      <label className="auth-field" htmlFor="backup-mfa-code">Six-digit verification code
        <input id="backup-mfa-code" type="text" inputMode="numeric" autoComplete="one-time-code" maxLength={6}
          value={code} onChange={(event) => setCode(event.target.value.replace(/\D/g, "").slice(0, 6))} disabled={busy} />
      </label>
      <button className="app-button" type="button" disabled={busy || code.length !== 6} onClick={() => void verifyBackup()}>{busy ? "Verifying…" : "Verify backup authenticator"}</button>
    </div>}
    {message ? <p className="app-state" role="status">{message}</p> : null}
    {error ? <p className="app-state" role="alert">{error}</p> : null}
  </section>;
}
