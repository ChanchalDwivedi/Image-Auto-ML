"use client";

import Link from "next/link";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import type { Preferences } from "@/lib/dashboard/types";

export default function SettingsPage() {
  const queryClient = useQueryClient();
  const [saveError, setSaveError] = useState(false);
  const [saving, setSaving] = useState(false);
  const preferences = useQuery({ queryKey: ["preferences"], queryFn: ({ signal }) => dashboardRequest<Preferences>("preferences", { signal }), retry: 1 });
  async function save(patch: Partial<Pick<Preferences, "theme" | "sidebar_collapsed" | "reduced_motion">>) {
    if (saving) return;
    setSaving(true);
    setSaveError(false);
    try {
      const saved = await dashboardRequest<Preferences>("preferences", { method: "PATCH", body: patch });
      queryClient.setQueryData<Preferences>(["preferences"], (current) => current ? { ...current, ...patch, updated_at: saved.updated_at } : saved);
      if (patch.theme) {
        document.documentElement.dataset.theme = patch.theme === "system" ? (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light") : patch.theme;
        try { localStorage.setItem("image-automl-theme", patch.theme); window.dispatchEvent(new Event("image-automl-theme-change")); } catch { /* Server preference remains authoritative. */ }
      }
    } catch { setSaveError(true); await preferences.refetch(); }
    finally { setSaving(false); }
  }
  return <div className="app-stack"><div className="app-page-head"><div><span className="eyebrow">Account</span><h1>Settings</h1><p>Appearance and account controls.</p></div></div>
    {preferences.isPending ? <div className="app-state" role="status">Loading preferences…</div> : preferences.isError ?
      <div className="app-state" role="alert">Preferences could not be loaded. <button type="button" onClick={() => preferences.refetch()}>Retry</button></div> :
      <section className="app-panel"><h2>Appearance</h2>
        <label className="app-field">Theme<select value={preferences.data.theme} disabled={saving} onChange={(event) => save({ theme: event.target.value as Preferences["theme"] })}><option value="system">System</option><option value="light">Light</option><option value="dark">Dark</option></select></label>
        <label className="app-check"><input type="checkbox" checked={preferences.data.sidebar_collapsed} disabled={saving} onChange={(event) => save({ sidebar_collapsed: event.target.checked })} /> Collapse desktop sidebar</label>
        <label className="app-check"><input type="checkbox" checked={preferences.data.reduced_motion} disabled={saving} onChange={(event) => save({ reduced_motion: event.target.checked })} /> Reduce motion</label>
      </section>}
    {saveError && <p className="app-state" role="alert">Preference could not be saved. Try again.</p>}
    <section className="app-panel"><h2>Account and privacy</h2><p className="app-muted">Change your name, email or password in <Link href="/dashboard/profile">Profile</Link>. Review the <Link href="/privacy">privacy draft</Link> for the proposed retention periods.</p><p className="app-muted">Self-service deletion, notification preferences and robot controls are pending; no action is available here yet.</p></section>
  </div>;
}
