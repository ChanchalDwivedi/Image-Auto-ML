"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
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
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const name = nameInput ?? profile.data?.full_name ?? "";
  const email = emailInput ?? profile.data?.email ?? "";
  async function updateName(event: React.FormEvent) {
    event.preventDefault(); if (busy) return;
    const parsed = z.string().trim().min(1).max(200).safeParse(name);
    if (!parsed.success) { setError("Enter a display name of at most 200 characters."); return; }
    setBusy(true); setError(""); setNotice("");
    try { const saved = await dashboardRequest<Profile>("profile", { method: "PATCH", body: { full_name: parsed.data } });
      queryClient.setQueryData(["profile"], saved); setNameInput(null); setNotice("Display name saved."); }
    catch { setError("Display name could not be saved. Try again."); }
    finally { setBusy(false); }
  }
  async function updateEmail(event: React.FormEvent) {
    event.preventDefault(); if (busy) return;
    const parsed = emailSchema.safeParse(email);
    if (!parsed.success) { setError("Enter a valid email address."); return; }
    const auth = browserAuth(); if (!auth) { setError("Account service unavailable."); return; }
    setBusy(true); setError(""); setNotice("");
    try { const result = await auth.auth.updateUser({ email: parsed.data });
      if (result.error) throw result.error;
      setNotice("Email change requested. Follow your provider’s confirmation instructions before using the new address."); }
    catch { setError("Email change could not be requested. Check your account and try again."); }
    finally { setBusy(false); }
  }
  async function updatePassword(event: React.FormEvent) {
    event.preventDefault(); if (busy) return;
    const parsed = resetSchema.safeParse({ password, confirmPassword: confirm });
    if (!parsed.success) { setError("Use at least 12 characters and match both passwords."); return; }
    const auth = browserAuth(); if (!auth) { setError("Account service unavailable."); return; }
    setBusy(true); setError(""); setNotice("");
    try { const result = await auth.auth.updateUser({ password: parsed.data.password });
      if (result.error) throw result.error;
      try {
        const signOut = await auth.auth.signOut({ scope: "global" });
        if (signOut.error) throw signOut.error;
      } catch {
        queryClient.clear(); await clearPrivateBrowserCaches();
        setError("Password changed, but sign-out could not be confirmed. Please sign out manually and sign in again.");
        return;
      }
      queryClient.clear(); await clearPrivateBrowserCaches(); router.replace("/login"); router.refresh(); }
    catch { setError("Password could not be changed. You may need to sign in again or use password recovery."); }
    finally { setBusy(false); setPassword(""); setConfirm(""); }
  }
  return <div className="app-stack"><div className="app-page-head"><div><span className="eyebrow">Account</span><h1>Profile</h1><p>Your verified account information and display name.</p></div></div>
    {profile.isPending ? <div className="app-state" role="status">Loading profile…</div> : profile.isError ?
      <div className="app-state" role="alert">Profile unavailable. <button type="button" onClick={() => profile.refetch()}>Retry</button></div> :
      <><section className="app-panel"><h2>Account details</h2><dl><div><dt>Email</dt><dd>{profile.data.email} · {profile.data.email_verified ? "Verified" : "Unverified"}</dd></div><div><dt>Created</dt><dd>{displayDate(profile.data.created_at)}</dd></div><div><dt>Role</dt><dd>{profile.data.role}</dd></div></dl></section>
        <form className="app-panel" onSubmit={updateName}><h2>Display name</h2><label className="app-field">Name<input value={name} maxLength={200} onChange={(event) => setNameInput(event.target.value)} required /></label><button className="app-button app-button-primary" disabled={busy}>Save name</button></form>
        <form className="app-panel" onSubmit={updateEmail}><h2>Change email</h2><p className="app-muted">The account service handles email confirmation. The current address remains active until the change is verified.</p><label className="app-field">New email<input type="email" value={email} maxLength={320} onChange={(event) => setEmailInput(event.target.value)} required /></label><button className="app-button" disabled={busy}>Request email change</button></form>
        <form className="app-panel" onSubmit={updatePassword}><h2>Change password</h2><p className="app-muted">Use a long passphrase or password manager. You will need to sign in again after the change.</p><label className="app-field">New password<input type="password" autoComplete="new-password" value={password} onChange={(event) => setPassword(event.target.value)} required /></label><label className="app-field">Confirm new password<input type="password" autoComplete="new-password" value={confirm} onChange={(event) => setConfirm(event.target.value)} required /></label><button className="app-button" disabled={busy}>Change password</button></form></>}
    {error && <p className="app-state" role="alert">{error}</p>}{notice && <p className="app-state" role="status">{notice}</p>}
  </div>;
}
