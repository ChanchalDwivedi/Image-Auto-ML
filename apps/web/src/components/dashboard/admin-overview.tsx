"use client";

import { useQuery } from "@tanstack/react-query";
import { Activity, Boxes, CircleAlert, FolderKanban, HardDrive, KeyRound, ShieldCheck, Users, Workflow } from "lucide-react";
import { dashboardRequest } from "@/lib/dashboard/client-api";

type Overview = {
  user_count: number;
  project_count: number;
  job_count: number;
  queue_depth: number;
  active_job_count: number;
  storage_bytes: number;
  retention_due_count: number;
  audit_event_count: number;
  provider_configured: boolean;
  alerts: string[];
  worker_available: boolean | null;
};

function formatBytes(value: number) {
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  if (value < 1024 * 1024 * 1024) return `${(value / (1024 * 1024)).toFixed(1)} MB`;
  return `${(value / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

export default function AdminOverview() {
  const query = useQuery({
    queryKey: ["admin", "overview"],
    queryFn: ({ signal }) => dashboardRequest<Overview>("admin/overview", { signal }),
    retry: false,
  });

  if (query.isPending) return <div className="app-state" role="status">Loading overview…</div>;
  if (query.isError) return <div className="app-state" role="alert">Could not load the admin overview. <button type="button" onClick={() => void query.refetch()}>Retry</button></div>;
  if (!query.data) return <div className="app-state" role="status">Overview data is unavailable.</div>;

  const overview = query.data;
  const metrics = [
    { label: "Platform users", value: overview.user_count, icon: Users, featured: true },
    { label: "Projects", value: overview.project_count, icon: FolderKanban },
    { label: "Processing jobs", value: overview.job_count, icon: Workflow },
    { label: "Queued jobs", value: overview.queue_depth, icon: Boxes },
    { label: "Active jobs", value: overview.active_job_count, icon: Activity },
    { label: "Tracked storage", value: formatBytes(overview.storage_bytes), icon: HardDrive },
    { label: "Retention due", value: overview.retention_due_count, icon: Boxes },
    { label: "Audit events", value: overview.audit_event_count, icon: ShieldCheck },
  ];

  const workerStatus = overview.worker_available === null
    ? "Not measured"
    : overview.worker_available ? "Available" : "Unavailable";

  const primaryMetrics = metrics.slice(0, 4);
  const operationsMetrics = metrics.slice(4);

  return <section className="admin-overview" aria-labelledby="admin-overview-title">
    <header className="admin-overview-heading">
      <span className="admin-insight-heading-icon"><Activity size={17} aria-hidden="true" /></span>
      <div><p className="admin-insight-breadcrumb">Administration / Overview</p><h2 id="admin-overview-title">System health</h2><p>Platform activity, service status, and operational alerts.</p></div>
    </header>

    <div className="admin-overview-grid" aria-label="Key platform metrics">
      {primaryMetrics.map(({ label, value, icon: Icon, featured }) => <article className={`admin-overview-card${featured ? " is-featured" : ""}`} key={label}>
        <span className="admin-overview-icon"><Icon size={18} aria-hidden="true" /></span>
        <span className="admin-overview-label">{label}</span>
        <strong className="admin-overview-value">{value}</strong>
      </article>)}
    </div>

    <div className="admin-overview-lower">
      <section className="admin-overview-panel" aria-labelledby="admin-service-health-title">
        <div className="admin-overview-panel-heading"><h3 id="admin-service-health-title">Service health</h3></div>
        <div className="admin-overview-health-row"><span><Activity size={17} aria-hidden="true" /> Worker</span><strong className={`admin-overview-status${overview.worker_available === true ? " is-available" : overview.worker_available === false ? " is-unavailable" : " is-unmeasured"}`}>{workerStatus}</strong></div>
        <div className="admin-overview-health-row"><span><KeyRound size={17} aria-hidden="true" /> Gemini provider</span><strong className={`admin-overview-status${overview.provider_configured ? " is-available" : " is-unavailable"}`}>{overview.provider_configured ? "Configured" : "Unavailable"}</strong></div>
      </section>

      <section className="admin-overview-panel" aria-labelledby="admin-alerts-title">
        <div className="admin-overview-panel-heading"><h3 id="admin-alerts-title">Operational alerts</h3><span className="admin-overview-alert-count">{overview.alerts.length}</span></div>
        {overview.alerts.length ? <ul className="admin-overview-alerts">{overview.alerts.map((alert) => <li key={alert}>{alert}</li>)}</ul> : <p className="admin-overview-clear">No operational alerts.</p>}
      </section>
    </div>

    <section className="admin-overview-operations" aria-labelledby="admin-operations-metrics-title">
      <div className="admin-overview-panel-heading"><div><h3 id="admin-operations-metrics-title">Operations</h3><p>Current activity and platform records</p></div><CircleAlert size={16} aria-hidden="true" /></div>
      <div className="admin-overview-secondary-grid" aria-label="Additional platform metrics">
        {operationsMetrics.map(({ label, value, icon: Icon }) => <article className="admin-overview-secondary-card" key={label}><span className="admin-overview-icon"><Icon size={15} aria-hidden="true" /></span><div><span>{label}</span><strong>{value}</strong></div></article>)}
      </div>
    </section>
  </section>;
}
