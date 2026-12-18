"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import type { ProjectStatus } from "@/lib/dashboard/types";

type Props = { id: string; name: string; status: ProjectStatus; revision?: number };

export default function LifecycleActions({ id, name, status, revision = 1 }: Props) {
  const router = useRouter();
  const [renaming, setRenaming] = useState(false);
  const [value, setValue] = useState(name);
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const canCancel = status === "queued" || status === "processing";
  const canRetry = status === "failed" || status === "cancelled" || status === "partially_completed";
  const canRename = status === "draft";

  async function request(path: string, method: "POST" | "PATCH" | "DELETE", body?: unknown) {
    setBusy(true); setError(null); setMessage(null);
    try {
      await dashboardRequest(path, { method, body: body ?? (method === "DELETE" ? {} : undefined) });
      setMessage("Saved.");
      router.refresh();
    } catch (value) {
      setError(value instanceof Error ? value.message : "The request could not be completed.");
    } finally { setBusy(false); }
  }

  async function rename(event: React.FormEvent) {
    event.preventDefault();
    const next = value.trim();
    if (next.length < 1 || next.length > 200) { setError("Project name must be between 1 and 200 characters."); return; }
    await request(`projects/${encodeURIComponent(id)}`, "PATCH", { expected_revision: revision, name: next });
    setRenaming(false);
  }

  return <section className="app-panel" aria-labelledby="lifecycle-heading">
    <div className="app-page-head"><div><span className="eyebrow">Project actions</span><h2 id="lifecycle-heading">Manage project</h2></div></div>
    <div className="app-actions" role="group" aria-label="Project lifecycle actions">
      {canRename ? <button type="button" className="app-button" onClick={() => setRenaming((current) => !current)} disabled={busy}>Rename</button> : null}
      {canCancel ? <button type="button" className="app-button" onClick={() => void request(`projects/${encodeURIComponent(id)}/processing/cancel`, "POST", {})} disabled={busy}>Cancel processing</button> : null}
      {canRetry ? <button type="button" className="app-button" onClick={() => void request(`projects/${encodeURIComponent(id)}/processing/retry`, "POST", {})} disabled={busy}>Retry processing</button> : null}
      <button type="button" className="app-button app-button-danger" onClick={() => setConfirming(true)} disabled={busy}>Delete project</button>
    </div>
    {renaming ? <form className="app-inline-form" onSubmit={rename}><label htmlFor="project-rename">Project name</label><input id="project-rename" value={value} maxLength={200} onChange={(event) => setValue(event.target.value)} autoFocus /><button type="submit" className="app-button app-button-primary" disabled={busy}>Save name</button><button type="button" className="app-button" onClick={() => { setValue(name); setRenaming(false); }} disabled={busy}>Cancel</button></form> : null}
    {confirming ? <div className="app-dialog-backdrop" role="presentation"><div className="app-dialog" role="alertdialog" aria-modal="true" aria-labelledby="delete-project-title" aria-describedby="delete-project-description"><h3 id="delete-project-title">Delete project?</h3><p id="delete-project-description">This removes the project and its retained results when deletion is configured. Type the project name to confirm.</p><label htmlFor="delete-project-confirm">Project name</label><input id="delete-project-confirm" value={value === name ? "" : value} onChange={(event) => setValue(event.target.value)} placeholder={name} autoFocus /><div className="app-actions"><button type="button" className="app-button" onClick={() => { setValue(name); setConfirming(false); }}>Keep project</button><button type="button" className="app-button app-button-danger" disabled={busy || value.trim() !== name} onClick={() => void request(`projects/${encodeURIComponent(id)}`, "DELETE").then(() => router.push("/dashboard/projects"))}>Delete permanently</button></div></div></div> : null}
    {message ? <p role="status" className="app-success">{message}</p> : null}{error ? <p role="alert" className="app-error">{error}</p> : null}
    {(status === "completed" || status === "partially_completed") ? <p className="app-muted">Results are retained according to the configured retention policy. Expiry and deletion notices appear when the service reports them.</p> : null}
  </section>;
}
