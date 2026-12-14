"use client";

import { use } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { dashboardRequest, displayDate, displayStatus } from "@/lib/dashboard/client-api";
import type { ProjectDetail } from "@/lib/dashboard/types";

export default function ProjectDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const project = useQuery({ queryKey: ["project", id], queryFn: ({ signal }) => dashboardRequest<ProjectDetail>(`projects/${encodeURIComponent(id)}`, { signal }), retry: 1 });
  return <div className="app-stack"><Link href="/dashboard/projects">← My Projects</Link>
    {project.isPending ? <div className="app-state" role="status">Loading project…</div> : project.isError ?
      <div className="app-state" role="alert">Project unavailable or could not be loaded. <button type="button" onClick={() => project.refetch()}>Retry</button></div> :
      <><div className="app-page-head"><div><span className="eyebrow">Project</span><h1>{project.data.name}</h1><p>Status: {displayStatus(project.data.status)}</p></div></div>
        <section className="app-panel"><h2>Details</h2><dl><div><dt>Created</dt><dd>{displayDate(project.data.created_at)}</dd></div><div><dt>Updated</dt><dd>{displayDate(project.data.updated_at)}</dd></div><div><dt>Architectures</dt><dd>{project.data.architectures?.join(", ") || "Not selected yet"}</dd></div><div><dt>Completed models</dt><dd>{project.data.completed_models ?? "Not tracked yet"}</dd></div><div><dt>Progress</dt><dd>{project.data.progress_percent === null ? "No total recorded" : `${project.data.progress_percent}%`}</dd></div></dl></section>
        <section className="app-panel"><h2>Classes</h2>{project.data.classes.length ? <ul>{project.data.classes.map((item) => <li key={item.id}><strong>{item.name}</strong>{item.description && <p>{item.description}</p>}</li>)}</ul> : <p className="app-muted">No classes recorded.</p>}</section></>}
  </div>;
}
