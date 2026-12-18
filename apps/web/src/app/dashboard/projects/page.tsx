"use client";

import { useState } from "react";
import { Illustration } from "@/components/illustration";
import { useQuery } from "@tanstack/react-query";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import type { ProjectList, ProjectStatus } from "@/lib/dashboard/types";
import { ProjectCard } from "@/components/dashboard/project-card";

const statuses: (ProjectStatus | "")[] = ["", "draft", "queued", "processing", "completed", "partially_completed", "failed", "cancelled"];

export default function ProjectsPage() {
  const [input, setInput] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [sort, setSort] = useState("updated_at");
  const [order, setOrder] = useState("desc");
  const [page, setPage] = useState(1);
  const [view, setView] = useState<"grid" | "list">("grid");
  const params = new URLSearchParams({ search, sort, order, page: String(page), page_size: "12" });
  if (status) params.set("status", status);
  const result = useQuery({ queryKey: ["projects", search, status, sort, order, page],
    queryFn: ({ signal }) => dashboardRequest<ProjectList>(`projects?${params}`, { signal }), retry: 1 });
  return <div><div className="app-page-head"><div><span className="eyebrow">Workspace</span><h1>My Projects</h1><p>Search and review projects in your account.</p></div></div>
    <form className="app-toolbar" onSubmit={(event) => { event.preventDefault(); setSearch(input.trim()); setPage(1); }}>
      <label>Search projects<input type="search" value={input} maxLength={100} onChange={(event) => setInput(event.target.value)} placeholder="Project name" /></label>
      <button type="submit">Search</button>
      <label>Status<select value={status} onChange={(event) => { setStatus(event.target.value); setPage(1); }}>{statuses.map((value) => <option key={value} value={value}>{value ? value.replaceAll("_", " ") : "All statuses"}</option>)}</select></label>
      <label>Sort by<select value={sort} onChange={(event) => { setSort(event.target.value); setPage(1); }}><option value="updated_at">Last updated</option><option value="created_at">Created</option><option value="name">Name</option><option value="status">Status</option></select></label>
      <label>Order<select value={order} onChange={(event) => { setOrder(event.target.value); setPage(1); }}><option value="desc">Descending</option><option value="asc">Ascending</option></select></label>
      <label>View<select value={view} onChange={(event) => setView(event.target.value as "grid" | "list")}><option value="grid">Grid</option><option value="list">List</option></select></label>
    </form>
    {result.isPending ? <div className="app-state" role="status">Loading projects…</div> : result.isError ?
      <div className="app-state" role="alert">Projects could not be loaded. <button type="button" onClick={() => result.refetch()}>Retry</button></div> :
      <>{result.data.items.length ? <div className={view === "grid" ? "app-project-grid" : "app-project-list"}>{result.data.items.map((project) => <ProjectCard key={project.id} project={project} />)}</div> :
        <div className="app-state"><Illustration className="state-illustration state-illustration-small" src={search || status ? "/illustrations/no-search-results.svg" : "/illustrations/no-projects.svg"} alt="" />{search || status ? "No projects match these filters." : "No projects yet. Project creation is not available in this stage."}</div>}
        <div className="app-pagination"><span>Page {page} · {result.data.total} {result.data.total === 1 ? "project" : "projects"}</span>
          <button className="app-button" type="button" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
          <button className="app-button" type="button" disabled={page * result.data.page_size >= result.data.total} onClick={() => setPage(page + 1)}>Next</button></div></>}
  </div>;
}
