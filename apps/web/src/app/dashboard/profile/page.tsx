"use client";

import { useRouter } from "next/navigation";
import { ShieldCheck } from "lucide-react";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";
import { browserAuth, clearPrivateBrowserCaches } from "@/lib/auth/browser";
import { emailSchema, resetSchema } from "@/lib/auth/validation";
import { dashboardRequest, displayDate } from "@/lib/dashboard/client-api";
import type { Profile } from "@/lib/dashboard/types";

export default function ProfilePage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const profile = useQuery({ queryKey: ["profile"], queryFn: ({ signal }) => dashboardRequest<Profile>("profile", { signal }), retry: 1 });
  const [nameInput, setNameInput] = useState<string | null>(null);
  const [emailInput, setEmailInput] = useState<string | null>(null);
  const [emailEditing, setEmailEditing] = useState(false);
  const [passwordEditing, setPasswordEditing] = useState(false);
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const name = nameInput ?? profile.data?.full_name ?? "";
  const email = emailInput ?? profile.data?.email ?? "";
  const words = name.trim().split(/\s+/).filter(Boolean);
  const firstName = words[0] ?? "";
  const lastName = words.slice(1).join(" ");
  const initials = (firstName[0] ?? profile.data?.email.trim()[0] ?? "?").toUpperCase();

  async function updateName(event: React.FormEvent) {
    event.preventDefault();
    if (busy) return;
    const parsed = z.string().trim().min(1).max(200).safeParse(name);
    if (!parsed.success) { setError("Enter a name of at most 200 characters."); return; }
    setBusy(true); setError(""); setNotice("");
    try {
      const saved = await dashboardRequest<Profile>("profile", { method: "PATCH", body: { full_name: parsed.data } });
      queryClient.setQueryData(["profile"], saved); setNameInput(null); setNotice("Profile name saved.");
    } catch { setError("Profile name could not be saved. Try again."); }
    finally { setBusy(false); }
  }

  async function updateEmail() {
    if (busy) return;
    const parsed = emailSchema.safeParse(email);
    if (!parsed.success) { setError("Enter a valid email address."); return; }
    const auth = browserAuth();
    if (!auth) { setError("Account service unavailable."); return; }
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await auth.auth.updateUser({ email: parsed.data });
      if (result.error) throw result.error;
      setNotice("Email change requested. Follow your provider’s confirmation instructions before using the new address.");
      setEmailEditing(false); setEmailInput(null);
    } catch { setError("Email change could not be requested. Check your account and try again."); }
    finally { setBusy(false); }
  }

  async function updatePassword(event: React.FormEvent) {
    event.preventDefault();
    if (busy) return;
    const parsed = resetSchema.safeParse({ password, confirmPassword: confirm });
    if (!parsed.success) { setError("Use at least 12 characters and match both passwords."); return; }
    const auth = browserAuth();
    if (!auth) { setError("Account service unavailable."); return; }
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await auth.auth.updateUser({ password: parsed.data.password });
      if (result.error) throw result.error;
      try {
        const signOut = await auth.auth.signOut({ scope: "global" });
        if (signOut.error) throw signOut.error;
      } catch {
        queryClient.clear(); await clearPrivateBrowserCaches();
        setError("Password changed, but sign-out could not be confirmed. Please sign out manually and sign in again.");
        return;
      }
      queryClient.clear(); await clearPrivateBrowserCaches(); router.replace("/login"); router.refresh();
    } catch { setError("Password could not be changed. You may need to sign in again or use password recovery."); }
    finally { setBusy(false); setPassword(""); setConfirm(""); }
  }

  return <div className="account-page">
    {profile.isPending ? <div className="app-state" role="status">Loading profile…</div> : profile.isError ?
      <div className="app-state" role="alert">Profile unavailable. <button type="button" onClick={() => profile.refetch()}>Retry</button></div> :
      <div className="account-layout">
        <div className="account-content">
          <header className="account-heading"><h1>Account</h1><p>Manage your profile and sign-in details.</p></header>
          <form className="account-section account-profile-form" onSubmit={updateName}>
            <div className="account-avatar" aria-hidden="true">{initials}</div>
            <div className="account-profile-fields">
              <h2>Profile</h2>
              <div className="account-name-grid">
                <label className="app-field">First name<input value={firstName} maxLength={200} onChange={(event) => setNameInput([event.target.value, lastName].filter(Boolean).join(" "))} required /></label>
                <label className="app-field">Last name<input value={lastName} maxLength={200} onChange={(event) => setNameInput([firstName, event.target.value].filter(Boolean).join(" "))} /></label>
              </div>
              <div className="account-email-row"><label className="app-field">Email<input type="email" value={email} maxLength={320} readOnly={!emailEditing} onChange={(event) => setEmailInput(event.target.value)} required /></label>
                {emailEditing ? <div className="account-form-actions"><button type="button" className="app-button" onClick={() => { setEmailEditing(false); setEmailInput(null); }}>Cancel</button><button type="button" className="app-button app-button-primary" onClick={() => void updateEmail()} disabled={busy}>Save email</button></div> : <button type="button" className="app-button" onClick={() => setEmailEditing(true)}>Edit email</button>}
              </div>
              <small className="account-email-note"><ShieldCheck size={14} />{profile.data.email_verified ? "Verified email · Used to sign in" : "Email not verified · Used to sign in"}</small>
              <button className="app-button app-button-primary account-save-profile" disabled={busy}>{busy ? "Saving…" : "Save changes"}</button>
            </div>
          </form>
          <section className="account-section account-password-section" aria-labelledby="password-heading">
            <div><h2 id="password-heading">Password</h2><p>Log in with your password instead of using temporary login codes.</p></div>
            {!passwordEditing ? <button type="button" className="app-button" onClick={() => setPasswordEditing(true)}>Change password</button> :
              <form className="account-password-form" onSubmit={updatePassword}><label className="app-field">New password<input type="password" autoComplete="new-password" value={password} onChange={(event) => setPassword(event.target.value)} required /></label><label className="app-field">Confirm new password<input type="password" autoComplete="new-password" value={confirm} onChange={(event) => setConfirm(event.target.value)} required /></label><div className="account-form-actions"><button type="button" className="app-button" onClick={() => { setPasswordEditing(false); setPassword(""); setConfirm(""); }}>Cancel</button><button className="app-button app-button-primary" disabled={busy}>{busy ? "Updating…" : "Update password"}</button></div></form>}
          </section>
          <section className="account-meta" aria-label="Account information"><span>Account created {displayDate(profile.data.created_at)}</span></section>
        </div>
      </div>}
    {error && <p className="app-state" role="alert">{error}</p>}{notice && <p className="app-state" role="status">{notice}</p>}
  </div>;
}
