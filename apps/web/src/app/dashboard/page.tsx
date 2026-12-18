"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import type { Profile, Summary } from "@/lib/dashboard/types";
import { ProjectCard } from "@/components/dashboard/project-card";
import { Illustration } from "@/components/illustration";

export default function DashboardPage() {
  const profile = useQuery({ queryKey: ["profile"], queryFn: ({ signal }) => dashboardRequest<Profile>("profile", { signal }), retry: 1 });
  const summary = useQuery({ queryKey: ["summary"], queryFn: ({ signal }) => dashboardRequest<Summary>("dashboard/summary", { signal }), retry: 1 });
  const greeting = profile.data?.full_name.trim() || profile.data?.email || "your account";
  return <div className="app-stack"><div className="app-page-head"><div><span className="eyebrow">Account overview</span><h1>Welcome, {greeting}</h1><p>Project activity from your account.</p></div>
    <Link className="app-button app-button-primary" href="/dashboard/projects/new">Create Project</Link></div>
    {profile.isError && <div className="app-state" role="alert">Your profile could not be loaded. <button type="button" onClick={() => profile.refetch()}>Retry</button></div>}
    {summary.isPending ? <div className="app-state" role="status">Loading your project summary…</div> : summary.isError ?
      <div className="app-state" role="alert">Your project summary could not be loaded. <button type="button" onClick={() => summary.refetch()}>Retry</button></div> :
      <><div className="app-stat-grid" aria-label="Project counts">
        <div className="app-stat"><span>All projects</span><strong>{summary.data.project_count}</strong></div>
        <div className="app-stat"><span>Queued or processing</span><strong>{summary.data.processing_count}</strong></div>
        <div className="app-stat"><span>Completed projects</span><strong>{summary.data.completed_count}</strong></div>
        <div className="app-stat"><span>Completed models</span><strong>{summary.data.model_count ?? "—"}</strong>{summary.data.model_count === null && <small className="app-muted">Model tracking is pending</small>}</div>
      </div><section className="app-panel" aria-labelledby="recent-heading"><div className="app-page-head"><div><h2 id="recent-heading">Recent projects</h2><p>Most recently updated projects in your account.</p></div><Link href="/dashboard/projects">View all</Link></div>
        {summary.data.recent_projects.length ? <div className="app-project-grid">{summary.data.recent_projects.map((project) => <ProjectCard key={project.id} project={project} />)}</div> :
          <div className="app-state"><Illustration className="state-illustration state-illustration-small" src="/illustrations/no-projects.svg" alt="" />No projects yet. Project creation is not available in this stage.</div>}</section></>}
  </div>;
}
