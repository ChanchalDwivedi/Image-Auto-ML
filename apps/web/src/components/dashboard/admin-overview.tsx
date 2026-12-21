"use client";

import { useQuery } from "@tanstack/react-query";
import { dashboardRequest } from "@/lib/dashboard/client-api";

type Overview = { user_count: number; project_count: number; job_count: number; notification_count: number; queue_depth: number; active_job_count: number; storage_bytes: number; retention_due_count: number; audit_event_count: number; provider_configured: boolean; alerts: string[]; worker_available: boolean | null };

function formatBytes(value: number) {
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / (1024 * 1024)).toFixed(1)} MB`;
}

export default function AdminOverview() {
  const query = useQuery({ queryKey: ["admin", "overview"], queryFn: ({ signal }) => dashboardRequest<Overview>("admin/overview", { signal }), retry: false });
  if (query.isPending) return <div className="app-state" role="status">Loading admin overview…</div>;
  if (query.isError) return <div className="app-state" role="alert">Admin metrics are unavailable. The overview API is not configured or you do not have access. <button type="button" onClick={() => void query.refetch()}>Retry</button></div>;
  if (!query.data) return <div className="app-state" role="status">No admin metrics are available.</div>;
  const cards: Array<[string, number | string]> = [["Users", query.data.user_count], ["Projects", query.data.project_count], ["Processing jobs", query.data.job_count], ["Queued", query.data.queue_depth], ["Active jobs", query.data.active_job_count], ["Notifications", query.data.notification_count], ["Storage", formatBytes(query.data.storage_bytes)], ["Retention due", query.data.retention_due_count], ["Audit events", query.data.audit_event_count], ["Worker monitoring", query.data.worker_available === null ? "Not measured" : query.data.worker_available ? "Available" : "Unavailable"], ["Provider", query.data.provider_configured ? "Configured" : "Unavailable"]];
  return <div className="app-stack"><div className="app-page-head"><div><span className="eyebrow">Admin overview</span><h1>System metrics</h1><p className="app-muted">Read-only operational metrics from the authorized administration service.</p></div></div><div className="app-grid app-grid-three">{cards.map(([label, value]) => <article className="app-panel" key={label}><span className="panel-label">{label}</span><strong>{value}</strong></article>)}</div><section className="app-panel"><h2>Operational alerts</h2>{query.data.alerts.length ? <ul>{query.data.alerts.map((alert) => <li key={alert}>{alert}</li>)}</ul> : <p className="app-muted">No operational alerts.</p>}</section></div>;
}
