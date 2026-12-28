"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { browserAuth, clearPrivateBrowserCaches } from "@/lib/auth/browser";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import type { Preferences } from "@/lib/dashboard/types";
import { AdminMfaSettings } from "@/components/auth/admin-mfa-settings";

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
  const consent = useQuery({ queryKey: ["privacy-consent"], queryFn: async ({ signal }) => (await dashboardRequest<{ consents: { purpose: string; granted: boolean; policy_version: string; consented_at: string | null; withdrawn_at: string | null }[] }>("privacy/consents", { signal })).consents[0], retry: 1 });
  const [privacySaving, setPrivacySaving] = useState(false);
  const [privacyError, setPrivacyError] = useState("");
  async function updateAssistantConsent(granted: boolean) {
    if (privacySaving) return;
    setPrivacySaving(true); setPrivacyError("");
    try {
      const saved = await dashboardRequest<typeof consent.data>("privacy/consents", { method: "PUT", body: { purpose: "assistant_external_processing", granted, policy_version: "2026-12-28-v1" } });
      queryClient.setQueryData(["privacy-consent"], saved);
    } catch { setPrivacyError("Privacy choice could not be saved. Try again."); await consent.refetch(); }
    finally { setPrivacySaving(false); }
  }
  async function downloadPersonalData() {
    try {
      const response = await fetch("/dashboard/api/v1/privacy/export", { credentials: "same-origin", cache: "no-store" });
      if (!response.ok) throw new Error("export unavailable");
      const blob = await response.blob(); const url = URL.createObjectURL(blob); const link = document.createElement("a");
      link.href = url; link.download = "personal-data.json"; document.body.append(link); link.click(); link.remove(); URL.revokeObjectURL(url);
    } catch { setPrivacyError("Data export could not be generated. Sign in again or retry shortly."); }
  }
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
  return <div className="settings-page"><div className="app-page-head"><div><h1>Settings</h1></div></div>
    <div className="settings-workspace">
    <div className="settings-body">
    {preferences.isPending ? <div className="app-state" role="status">Loading preferences…</div> : preferences.isError ?
      <div className="app-state" role="alert">Preferences could not be loaded. <button type="button" onClick={() => preferences.refetch()}>Retry</button></div> :
      <section className="settings-section">
        <div className="settings-options"><label className="app-field">Theme<select value={preferences.data.theme === "dark" ? "dark" : "light"} disabled={saving} onChange={(event) => save({ theme: event.target.value as Preferences["theme"] })}><option value="light">Light</option><option value="dark">Dark</option></select></label></div>
        <div className="settings-checkboxes"><label className="app-check"><input type="checkbox" checked={preferences.data.sidebar_collapsed} disabled={saving} onChange={(event) => save({ sidebar_collapsed: event.target.checked })} /> Collapse desktop sidebar</label>
        <label className="app-check"><input type="checkbox" checked={preferences.data.reduced_motion} disabled={saving} onChange={(event) => save({ reduced_motion: event.target.checked })} /> Reduce motion</label></div>
      </section>}
    {saveError && <p className="app-state" role="alert">Preference could not be saved. Try again.</p>}
    <section className="settings-section"><h2>Privacy</h2><p>Choose whether your assistant prompts and the minimum relevant workspace context may be sent to Google Gemini to generate an answer. This is optional; local answers remain available.</p>
      {consent.isPending ? <p className="app-muted">Loading privacy choice…</p> : consent.isError ? <p className="app-state" role="alert">Privacy choice could not be loaded. <button type="button" onClick={() => consent.refetch()}>Retry</button></p> : <label className="app-check"><input type="checkbox" checked={consent.data.granted} disabled={privacySaving} onChange={(event) => updateAssistantConsent(event.target.checked)} /> Allow external assistant processing by Google Gemini</label>}
      <p className="app-muted">Choice version: 2026-12-28-v1. Saved consent and withdrawal timestamps are available to your account.</p>
      {privacyError && <p className="app-state" role="alert">{privacyError}</p>}
      <div className="app-actions"><button type="button" className="app-button" onClick={downloadPersonalData}>Download personal data</button></div>
      <p className="app-muted">The JSON export contains your account email and profile, project names and status, project classes, preferences, and privacy choice records. It does not contain authentication credentials or large image and model artifacts.</p>
    </section>
    <section className="settings-section"><h2>Account</h2><p>Delete your account and associated data.</p><div className="app-actions"><button type="button" className="app-button app-button-danger" onClick={() => { setDeletionConfirmation(""); setDeletionError(""); setDeletionOpen(true); }} disabled={deleting}>Delete account</button></div><p className="app-muted">Deleting your account permanently removes your projects, models, exports, reports, conversations and account preferences.</p></section>
    <AdminMfaSettings />
    </div></div>
    {deletionError && <p className="app-state" role="alert">{deletionError}</p>}
    {deletionOpen ? <div className="app-dialog-backdrop" role="presentation"><div className="app-dialog" role="alertdialog" aria-modal="true" aria-labelledby="delete-account-title" aria-describedby="delete-account-description"><h3 id="delete-account-title">Delete account permanently?</h3><p id="delete-account-description">This permanently removes your account data, projects, trained models, exports, reports and conversations. Active processing will be cancelled first. This cannot be undone.</p><label htmlFor="delete-account-confirm">Type DELETE to confirm</label><input id="delete-account-confirm" value={deletionConfirmation} onChange={(event) => setDeletionConfirmation(event.target.value)} autoComplete="off" autoFocus disabled={deleting} aria-invalid={deletionConfirmation.length > 0 && deletionConfirmation !== "DELETE"} /><div className="app-actions"><button type="button" className="app-button" onClick={() => setDeletionOpen(false)} disabled={deleting}>Keep account</button><button type="button" className="app-button app-button-danger" onClick={deleteAccount} disabled={deleting || deletionConfirmation !== "DELETE"}>{deleting ? "Deleting account…" : "Delete permanently"}</button></div></div></div> : null}
  </div>;
}
