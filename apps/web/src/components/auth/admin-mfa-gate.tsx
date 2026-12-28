"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Image from "next/image";
import { browserAuth } from "@/lib/auth/browser";

type TotpFactor = { id: string; factor_type: string; status: string; friendly_name?: string | null };
type Enrollment = { id: string; qrCode: string; secret: string };

export function AdminMfaGate({ nextPath, hasVerifiedTotp }: { nextPath: string; hasVerifiedTotp: boolean }) {
  const router = useRouter();
  const [factors, setFactors] = useState<TotpFactor[]>([]);
  const [factorId, setFactorId] = useState("");
  const [enrollment, setEnrollment] = useState<Enrollment | null>(null);
  const [showManualKey, setShowManualKey] = useState(false);
  const [code, setCode] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [confirmed, setConfirmed] = useState(false);

  useEffect(() => {
    let active = true;
    async function load() {
      const auth = browserAuth();
      if (!auth) { setError("Authentication is unavailable. Sign in again shortly."); setLoading(false); return; }
      const { data, error: listError } = await auth.auth.mfa.listFactors();
      if (listError) { setError("Your authenticator status could not be checked. Please sign in again."); setLoading(false); return; }
      const totp = (data.all ?? []).filter((factor) => factor.factor_type === "totp") as TotpFactor[];
      const verified = totp.filter((factor) => factor.status === "verified");
      if (!active) return;
      setFactors(verified);
      setFactorId(verified[0]?.id ?? "");
      if (hasVerifiedTotp && verified.length === 0) {
        setError("Your verified authenticator could not be confirmed. Sign out and contact the platform owner.");
        setLoading(false);
        return;
      }
      // An abandoned enrollment is not an active factor. Remove stale pending
      // enrollments so the next setup starts with a secret the user can see.
      for (const factor of totp.filter((entry) => entry.status !== "verified")) {
        const { error: cleanupError } = await auth.auth.mfa.unenroll({ factorId: factor.id });
        if (cleanupError && active) setError("A previous setup could not be cleared. Sign out and contact the account owner.");
      }
      if (active) setLoading(false);
    }
    void load();
    return () => { active = false; };
  }, []);

  async function beginEnrollment() {
    const auth = browserAuth();
    if (!auth || busy) return;
    setBusy(true); setError("");
    try {
      const { data, error: enrollError } = await auth.auth.mfa.enroll({
        factorType: "totp", friendlyName: "Administrator authenticator",
      });
      if (enrollError || data.type !== "totp") throw new Error("enrollment failed");
      setEnrollment({ id: data.id, qrCode: data.totp.qr_code, secret: data.totp.secret });
    } catch {
      setError("Authenticator setup could not start. Please try again.");
    } finally { setBusy(false); }
  }

  async function verify() {
    const auth = browserAuth();
    const selectedFactorId = enrollment?.id ?? factorId;
    if (!auth || busy || !selectedFactorId || !/^\d{6}$/.test(code.trim())) return;
    setBusy(true); setError("");
    try {
      const challenge = await auth.auth.mfa.challenge({ factorId: selectedFactorId });
      if (challenge.error) throw new Error("challenge failed");
      const result = await auth.auth.mfa.verify({
        factorId: selectedFactorId,
        challengeId: challenge.data.id,
        code: code.trim(),
      });
      if (result.error) throw new Error("verification failed");
      const assurance = await auth.auth.mfa.getAuthenticatorAssuranceLevel();
      if (assurance.error || assurance.data.currentLevel !== "aal2") throw new Error("assurance did not upgrade");
      // Supabase verify rotates the current session and signs out other sessions.
      // Refresh again so all server-rendered and proxied requests use AAL2.
      const refreshed = await auth.auth.refreshSession();
      if (refreshed.error || !refreshed.data.session) throw new Error("session refresh failed");
      setEnrollment(null); setCode("");
      setConfirmed(true);
      window.setTimeout(() => {
        router.replace(nextPath);
        router.refresh();
      }, 700);
    } catch {
      setError("That code could not be verified. Check the six-digit code and try again.");
    } finally { setBusy(false); }
  }

  async function signOut() {
    const auth = browserAuth();
    if (auth) await auth.auth.signOut({ scope: "local" });
    router.replace("/login");
    router.refresh();
  }

  const isEnrollment = !hasVerifiedTotp && factors.length === 0;
  return <main className="auth-page"><section className="auth-card auth-card-compact" aria-labelledby="admin-mfa-title">
    <div className="auth-form-inner">
      <p className="auth-eyebrow">Administrator security</p>
      <h1 id="admin-mfa-title">{isEnrollment ? "Set up an authenticator" : "Verify your authenticator"}</h1>
      <p className="auth-intro">{isEnrollment
        ? "Administrator access requires a TOTP authenticator. Regular user accounts are not asked to enroll."
        : "Enter the current six-digit code from your authenticator app to continue."}</p>
      {loading ? <p role="status">Checking authenticator status…</p> : <>
        {isEnrollment && !enrollment ? <button className="auth-submit" type="button" onClick={beginEnrollment} disabled={busy}>Set up TOTP authenticator</button> : null}
        {enrollment ? <div className="admin-mfa-enrollment">
          <p>Scan this QR code with your authenticator app.</p>
          {/* Supabase returns an SVG data URL for this enrollment only. */}
          <Image className="admin-mfa-qr" src={enrollment.qrCode} alt="TOTP authenticator setup QR code" width={210} height={210} unoptimized />
          <button className="admin-mfa-link" type="button" onClick={() => setShowManualKey((visible) => !visible)}>
            {showManualKey ? "Hide manual setup key" : "Can’t scan? Show manual setup key"}
          </button>
          {showManualKey ? <code className="admin-mfa-secret" aria-label="Manual TOTP setup key">{enrollment.secret}</code> : null}
        </div> : null}
        {!isEnrollment && factors.length > 1 ? <label className="auth-field" htmlFor="admin-mfa-factor">Authenticator
          <select id="admin-mfa-factor" value={factorId} onChange={(event) => setFactorId(event.target.value)}>
            {factors.map((factor) => <option key={factor.id} value={factor.id}>{factor.friendly_name || "TOTP authenticator"}</option>)}
          </select>
        </label> : null}
        {(!isEnrollment || enrollment) ? <form className="auth-form" onSubmit={(event) => { event.preventDefault(); void verify(); }}>
          <label className="auth-field" htmlFor="admin-mfa-code">Six-digit verification code
            <input id="admin-mfa-code" type="text" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6}
              value={code} onChange={(event) => setCode(event.target.value.replace(/\D/g, "").slice(0, 6))} disabled={busy} />
          </label>
          <button className="auth-submit" type="submit" disabled={busy || code.length !== 6}>{busy ? "Verifying…" : isEnrollment ? "Confirm authenticator" : "Verify and continue"}</button>
        </form> : null}
      </>}
      {error ? <p className="auth-field-error" role="alert">{error}</p> : null}
      {confirmed ? <p className="admin-mfa-confirmed" role="status">Authenticator verified. Administrator access is enabled.</p> : null}
      <p className="admin-mfa-recovery-help">Lost access to every authenticator? Contact the platform owner through your established verified channel. The owner must verify your identity out of band, revoke your sessions, and remove only your lost factors using trusted Supabase Auth administration. Keep administrator access blocked until you sign in freshly and verify a new TOTP authenticator.</p>
      <button className="admin-mfa-link" type="button" onClick={signOut} disabled={busy}>Sign out</button>
    </div>
  </section></main>;
}
