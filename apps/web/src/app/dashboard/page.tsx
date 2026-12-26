"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import type { Profile, Summary } from "@/lib/dashboard/types";
import { ProjectCard } from "@/components/dashboard/project-card";
import { Illustration } from "@/components/illustration";
import { CheckCircle2, FolderKanban, LoaderCircle } from "lucide-react";

export default function DashboardPage() {
  const profile = useQuery({ queryKey: ["profile"], queryFn: ({ signal }) => dashboardRequest<Profile>("profile", { signal }), retry: 1 });
  const summary = useQuery({ queryKey: ["summary"], queryFn: ({ signal }) => dashboardRequest<Summary>("dashboard/summary", { signal }), retry: 1 });
  const greeting = profile.data?.full_name.trim() || profile.data?.email || "there";
  return <div className="dashboard-home app-stack"><div className="dashboard-welcome"><div><p>Welcome back, {greeting}</p><h1>Dashboard</h1></div>
    <Link className="app-button app-button-primary" href="/dashboard/projects/new">Create Project</Link></div>
    {profile.isError && <div className="app-state" role="alert">Your profile could not be loaded. <button type="button" onClick={() => profile.refetch()}>Retry</button></div>}
    {summary.isPending ? <div className="app-state" role="status">Loading your project summary…</div> : summary.isError ?
      <div className="app-state" role="alert">Your project summary could not be loaded. <button type="button" onClick={() => summary.refetch()}>Retry</button></div> :
      <><div className="dashboard-stat-grid" aria-label="Project counts">
        <div className="dashboard-stat-card"><span className="dashboard-stat-icon"><FolderKanban size={19} aria-hidden="true" /></span><div><span>All projects</span><strong>{summary.data.project_count}</strong></div></div>
        <div className="dashboard-stat-card"><span className="dashboard-stat-icon"><LoaderCircle size={19} aria-hidden="true" /></span><div><span>Queued or processing</span><strong>{summary.data.processing_count}</strong></div></div>
        <div className="dashboard-stat-card"><span className="dashboard-stat-icon"><CheckCircle2 size={19} aria-hidden="true" /></span><div><span>Completed projects</span><strong>{summary.data.completed_count}</strong></div></div>
      </div><section className="dashboard-project-section" aria-labelledby="recent-heading"><div className="dashboard-project-heading"><h2 id="recent-heading">My projects</h2><Link href="/dashboard/projects">View all</Link></div>
        {summary.data.recent_projects.length ? <div className="app-project-grid">{summary.data.recent_projects.map((project) => <ProjectCard key={project.id} project={project} />)}</div> :
          <div className="dashboard-empty-state"><Illustration className="state-illustration state-illustration-small" src="/illustrations/no-projects.svg" alt="" /><div><strong>No projects yet</strong><p>Create a project to start defining image classes and comparing model architectures.</p></div><Link className="app-button app-button-primary" href="/dashboard/projects/new">Create your first project</Link></div>}</section></>}
  </div>;
}
