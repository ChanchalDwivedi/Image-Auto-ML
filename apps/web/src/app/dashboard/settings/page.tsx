"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { browserAuth, clearPrivateBrowserCaches } from "@/lib/auth/browser";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import type { Preferences } from "@/lib/dashboard/types";

export default function SettingsPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [saveError, setSaveError] = useState(false);
  const [saving, setSaving] = useState(false);
  const [deletionOpen, setDeletionOpen] = useState(false);
  const [deletionConfirmation, setDeletionConfirmation] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [deletionError, setDeletionError] = useState("");
  const preferences = useQuery({ queryKey: ["preferences"], queryFn: ({ signal }) => dashboardRequest<Preferences>("preferences", { signal }), retry: 1 });
  async function save(patch: Partial<Pick<Preferences, "theme" | "sidebar_collapsed" | "reduced_motion">>) {
    if (saving) return;
    setSaving(true);
    setSaveError(false);
    try {
      const saved = await dashboardRequest<Preferences>("preferences", { method: "PATCH", body: patch });
      queryClient.setQueryData<Preferences>(["preferences"], (current) => current ? { ...current, ...patch, updated_at: saved.updated_at } : saved);
      if (patch.theme) {
        document.documentElement.dataset.theme = patch.theme === "dark" ? "dark" : "light";
        try { localStorage.setItem("image-automl-theme", patch.theme); window.dispatchEvent(new Event("image-automl-theme-change")); } catch { /* Server preference remains authoritative. */ }
      }
    } catch { setSaveError(true); await preferences.refetch(); }
    finally { setSaving(false); }
  }
  async function deleteAccount() {
    if (deleting || deletionConfirmation !== "DELETE") return;
    setDeleting(true); setDeletionError("");
    try {
      await dashboardRequest<{ status: string }>("account/deletion", { method: "POST", body: { confirmation: "DELETE" } });
      const auth = browserAuth();
      if (auth) {
        const signedOut = await auth.auth.signOut({ scope: "global" });
        if (signedOut.error) await auth.auth.signOut({ scope: "local" });
      }
      queryClient.clear();
      await clearPrivateBrowserCaches();
      router.replace("/login");
      router.refresh();
    } catch (value) {
      const status = typeof value === "object" && value !== null && "status" in value ? Number(value.status) : 0;
      setDeletionError(status === 401 ? "Your session has expired. Sign in again before deleting your account." :
        status === 403 ? "For security, sign out and sign in again, then retry account deletion." :
        status === 503 ? "Account deletion is not available right now. Your account was not removed; try again later." :
        "Account deletion could not be completed. Your account was not removed; try again.");
    } finally { setDeleting(false); }
  }
  return <div className="app-stack"><div className="app-page-head"><div><span className="eyebrow">Account</span><h1>Settings</h1><p>Appearance and account controls.</p></div></div>
    {preferences.isPending ? <div className="app-state" role="status">Loading preferences…</div> : preferences.isError ?
      <div className="app-state" role="alert">Preferences could not be loaded. <button type="button" onClick={() => preferences.refetch()}>Retry</button></div> :
      <section className="app-panel"><h2>Appearance</h2>
        <label className="app-field">Theme<select value={preferences.data.theme === "dark" ? "dark" : "light"} disabled={saving} onChange={(event) => save({ theme: event.target.value as Preferences["theme"] })}><option value="light">Light</option><option value="dark">Dark</option></select></label>
        <label className="app-check"><input type="checkbox" checked={preferences.data.sidebar_collapsed} disabled={saving} onChange={(event) => save({ sidebar_collapsed: event.target.checked })} /> Collapse desktop sidebar</label>
        <label className="app-check"><input type="checkbox" checked={preferences.data.reduced_motion} disabled={saving} onChange={(event) => save({ reduced_motion: event.target.checked })} /> Reduce motion</label>
      </section>}
    {saveError && <p className="app-state" role="alert">Preference could not be saved. Try again.</p>}
    <section className="app-panel"><h2>Account and privacy</h2><p className="app-muted">Change your name, email or password in <Link href="/dashboard/profile">Profile</Link>. Review the <Link href="/privacy">privacy draft</Link> for the proposed retention periods.</p><div className="app-actions"><button type="button" className="app-button app-button-danger" onClick={() => { setDeletionConfirmation(""); setDeletionError(""); setDeletionOpen(true); }} disabled={deleting}>Delete account</button></div><p className="app-muted">Deleting your account permanently removes your projects, models, exports, reports, conversations and account preferences.</p></section>
    {deletionError && <p className="app-state" role="alert">{deletionError}</p>}
    {deletionOpen ? <div className="app-dialog-backdrop" role="presentation"><div className="app-dialog" role="alertdialog" aria-modal="true" aria-labelledby="delete-account-title" aria-describedby="delete-account-description"><h3 id="delete-account-title">Delete account permanently?</h3><p id="delete-account-description">This permanently removes your account data, projects, trained models, exports, reports and conversations. Active processing will be cancelled first. This cannot be undone.</p><label htmlFor="delete-account-confirm">Type DELETE to confirm</label><input id="delete-account-confirm" value={deletionConfirmation} onChange={(event) => setDeletionConfirmation(event.target.value)} autoComplete="off" autoFocus disabled={deleting} aria-invalid={deletionConfirmation.length > 0 && deletionConfirmation !== "DELETE"} /><div className="app-actions"><button type="button" className="app-button" onClick={() => setDeletionOpen(false)} disabled={deleting}>Keep account</button><button type="button" className="app-button app-button-danger" onClick={deleteAccount} disabled={deleting || deletionConfirmation !== "DELETE"}>{deleting ? "Deleting account…" : "Delete permanently"}</button></div></div></div> : null}
  </div>;
}
