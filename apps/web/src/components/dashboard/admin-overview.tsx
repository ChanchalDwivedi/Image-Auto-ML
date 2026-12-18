"use client";

import { useQuery } from "@tanstack/react-query";
import { dashboardRequest } from "@/lib/dashboard/client-api";

type Overview = { user_count: number; project_count: number; job_count: number; notification_count: number; worker_available: boolean | null };

export default function AdminOverview() {
  const query = useQuery({ queryKey: ["admin", "overview"], queryFn: ({ signal }) => dashboardRequest<Overview>("admin/overview", { signal }), retry: false });
  if (query.isPending) return <div className="app-state" role="status">Loading admin overview…</div>;
  if (query.isError) return <div className="app-state" role="alert">Admin metrics are unavailable. The overview API is not configured or you do not have access. <button type="button" onClick={() => void query.refetch()}>Retry</button></div>;
  if (!query.data) return <div className="app-state" role="status">No admin metrics are available.</div>;
  const cards: Array<[string, number | string]> = [["Users", query.data.user_count], ["Projects", query.data.project_count], ["Processing jobs", query.data.job_count], ["Notifications", query.data.notification_count], ["Worker monitoring", query.data.worker_available === null ? "Not monitored" : query.data.worker_available ? "Available" : "Unavailable"]];
  return <div className="app-stack"><div className="app-page-head"><div><span className="eyebrow">Admin overview</span><h1>System metrics</h1><p className="app-muted">Read-only counts from the admin database service. Job count includes all recorded jobs.</p></div></div><div className="app-grid app-grid-three">{cards.map(([label, value]) => <article className="app-panel" key={label}><span className="panel-label">{label}</span><strong>{value}</strong></article>)}</div><section className="app-panel"><h2>Unavailable controls and telemetry</h2><p className="app-muted">Queue depth, host/container CPU and memory, provider usage, model analytics, audit logs, and user/job controls are not currently recorded or supported by the backend.</p></section></div>;
}
