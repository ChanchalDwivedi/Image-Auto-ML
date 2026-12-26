"use client";

import { useRouter } from "next/navigation";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { AlertTriangle, MoreHorizontal, PencilLine } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { dashboardRequest, deleteProject, displayDate, renameProject, displayStatus } from "@/lib/dashboard/client-api";
import type { Project, ProjectDetail } from "@/lib/dashboard/types";

export function ProjectCard({ project }: { project: Project }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const menuRef = useRef<HTMLDetailsElement>(null);
  const renameDialogRef = useRef<HTMLFormElement>(null);
  const deleteDialogRef = useRef<HTMLDivElement>(null);
  const [dialog, setDialog] = useState<"rename" | "delete" | null>(null);
  const [value, setValue] = useState(project.name);
  const [deletePhrase, setDeletePhrase] = useState("");
  const [revision, setRevision] = useState<number | null>(null);
  const [serverName, setServerName] = useState(project.name);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const isDraft = project.status === "draft";
  const opensProcessing = ["queued", "processing", "failed", "cancelled"].includes(project.status);
  const hasResults = project.status === "completed" || project.status === "partially_completed";
  const projectHref = isDraft ? `/dashboard/projects/new?draft=${encodeURIComponent(project.id)}`
    : opensProcessing ? `/dashboard/projects/${encodeURIComponent(project.id)}/processing`
    : hasResults ? `/dashboard/projects/${encodeURIComponent(project.id)}/results`
    : `/dashboard/projects#project-${encodeURIComponent(project.id)}`;
  const canRename = project.status !== "processing" && project.status !== "queued";
  const initial = project.name.trim().charAt(0).toLocaleUpperCase() || "P";
  const closeDialog = useCallback(() => {
    setDialog(null);
    setError(null);
    menuRef.current?.querySelector("summary")?.focus();
  }, []);

  useEffect(() => {
    function closeMenuOutside(event: PointerEvent) {
      if (event.target instanceof Node && menuRef.current?.open && !menuRef.current.contains(event.target)) {
        menuRef.current.removeAttribute("open");
      }
    }
    document.addEventListener("pointerdown", closeMenuOutside);
    return () => document.removeEventListener("pointerdown", closeMenuOutside);
  }, []);

  useEffect(() => {
    if (!dialog) return;
    const container = renameDialogRef.current ?? deleteDialogRef.current;
    const getFocusable = () => container ? Array.from(container.querySelectorAll<HTMLElement>("button:not([disabled]), input:not([disabled])")) : [];
    getFocusable()[0]?.focus();
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape" && !busy) { event.preventDefault(); closeDialog(); return; }
      if (event.key !== "Tab") return;
      const items = getFocusable();
      const first = items[0]; const last = items.at(-1);
      if (!first || !last) return;
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [dialog, busy, closeDialog]);

  async function openDialog(kind: "rename" | "delete") {
    setBusy(true);
    setError(null);
    try {
      const latest = await dashboardRequest<ProjectDetail>(`projects/${encodeURIComponent(project.id)}`);
      setRevision(latest.revision);
      setServerName(latest.name);
      setValue(kind === "delete" ? "" : latest.name);
      setDeletePhrase("");
      setDialog(kind);
      menuRef.current?.removeAttribute("open");
    } catch {
      setError("Project options couldn’t be loaded. Please try again.");
      menuRef.current?.removeAttribute("open");
    } finally { setBusy(false); }
  }

  async function refreshProjects() {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: ["projects"] }),
      queryClient.invalidateQueries({ queryKey: ["project", project.id] }),
      queryClient.invalidateQueries({ queryKey: ["summary"] }),
    ]);
    router.refresh();
  }

  async function rename(event: React.FormEvent) {
    event.preventDefault();
    const nextName = value.trim();
    if (nextName.length < 3 || nextName.length > 80) {
      setError("Project name must be between 3 and 80 characters.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      if (revision === null) throw new Error("Reload the project and try again.");
      await renameProject(project.id, revision, nextName);
      setDialog(null);
      menuRef.current?.querySelector("summary")?.focus();
      await refreshProjects();
    } catch {
      setError("The project name couldn’t be saved. Please try again.");
    } finally { setBusy(false); }
  }

  async function remove() {
    setBusy(true);
    setError(null);
    try {
      if (revision === null) throw new Error("Reload the project and try again.");
      await deleteProject(project.id, revision, serverName);
      setDialog(null);
      await refreshProjects();
    } catch {
      setError("The project couldn’t be deleted. Please try again.");
    } finally { setBusy(false); }
  }

  return <article className="app-project-card" id={`project-${project.id}`}>
    <div className="project-card-heading"><div className="project-card-identity"><span className="project-card-avatar" aria-hidden="true">{initial}</span><div><Link className="project-card-open" href={projectHref}>{project.name}</Link><span className="app-status">{displayStatus(project.status)}</span></div></div>
      <details className="project-card-menu" ref={menuRef}><summary aria-label={`Actions for ${project.name}`} title="Project actions"><MoreHorizontal size={20} aria-hidden="true" /></summary><div className="project-card-menu-items">
        <button type="button" disabled={!canRename || busy} title={canRename ? undefined : "Available after processing finishes"} onClick={() => void openDialog("rename")}>Rename project</button>
        <button type="button" className="is-danger" disabled={busy} onClick={() => void openDialog("delete")}>Delete project</button>
      </div></details>
    </div>
    <div className="project-card-metadata">
      <div><span>Created</span><strong>{displayDate(project.created_at)}</strong></div>
      <div><span>Updated</span><strong>{displayDate(project.updated_at)}</strong></div>
      <div className="project-card-progress"><span>Progress</span>{project.progress_percent === null ? <strong>{project.status === "draft" ? "Not started" : "Unavailable"}</strong> : <><strong>{project.progress_percent}%</strong><progress aria-label={`${project.name} progress`} value={project.progress_percent} max="100" /></>}</div>
      <p className="project-card-class-count">{project.class_count} {project.class_count === 1 ? "class" : "classes"}</p>
    </div>
    <section className="project-card-architectures" aria-labelledby={`project-architectures-${project.id}`}>
      <div className="project-card-section-heading"><h3 id={`project-architectures-${project.id}`}>Architectures</h3>{project.architectures?.length ? <span>{project.architectures.length}</span> : null}</div>
      {project.architectures?.length ? <ol className="project-card-architecture-list">{project.architectures.map((architecture, index) => <li key={`${architecture}-${index}`}><span aria-hidden="true">{index + 1}</span><strong>{architecture}</strong></li>)}</ol> : <p className="project-card-architectures-empty">Not selected yet</p>}
    </section>
    {dialog === "rename" ? <div className="app-dialog-backdrop project-dialog-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget && !busy) closeDialog(); }}><form ref={renameDialogRef} className="app-dialog project-action-dialog" role="dialog" aria-modal="true" aria-labelledby={`rename-title-${project.id}`} onSubmit={(event) => void rename(event)}><span className="project-dialog-icon" aria-hidden="true"><PencilLine size={23} /></span><h2 id={`rename-title-${project.id}`}>Rename project</h2><p>Give your project a new name. Its classes and saved progress will stay the same.</p><div className="project-dialog-divider" /><label htmlFor={`rename-project-${project.id}`}>Project name<input id={`rename-project-${project.id}`} value={value} maxLength={80} minLength={3} onChange={(event) => setValue(event.target.value)} /></label>{error && <p className="app-error" role="alert">{error}</p>}<div className="project-dialog-actions"><button type="button" className="app-button" onClick={closeDialog} disabled={busy}>Cancel</button><button type="submit" className="app-button app-button-primary" disabled={busy}>{busy ? "Saving…" : "Save changes"}</button></div></form></div> : null}
    {dialog === "delete" ? <div className="app-dialog-backdrop project-dialog-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget && !busy) closeDialog(); }}><div ref={deleteDialogRef} className="app-dialog project-action-dialog project-delete-dialog" role="alertdialog" aria-modal="true" aria-labelledby={`delete-title-${project.id}`} aria-describedby={`delete-description-${project.id}`}><span className="project-dialog-icon project-dialog-icon-danger" aria-hidden="true"><AlertTriangle size={23} /></span><h2 id={`delete-title-${project.id}`}>Delete project</h2><p id={`delete-description-${project.id}`}>This will request deletion of this project and its saved results.</p><div className="project-delete-warning"><strong>Warning</strong><span>Deleting a project may not be reversible after cleanup starts.</span></div><label htmlFor={`delete-project-${project.id}`}>Enter the project name <strong>{serverName}</strong> to continue<input id={`delete-project-${project.id}`} value={value} onChange={(event) => setValue(event.target.value)} autoFocus /></label><label htmlFor={`delete-project-phrase-${project.id}`}>To verify, type <strong>delete my project</strong><input id={`delete-project-phrase-${project.id}`} value={deletePhrase} onChange={(event) => setDeletePhrase(event.target.value)} /></label>{error && <p className="app-error" role="alert">{error}</p>}<div className="project-dialog-actions"><button type="button" className="app-button" onClick={closeDialog} disabled={busy}>Cancel</button><button type="button" className="app-button app-button-danger" onClick={() => void remove()} disabled={busy || value.trim() !== serverName || deletePhrase.trim().toLowerCase() !== "delete my project"}>{busy ? "Deleting…" : "Delete project"}</button></div></div></div> : null}
    {dialog === null && error ? <p className="app-error" role="alert">{error}</p> : null}
  </article>;
}
