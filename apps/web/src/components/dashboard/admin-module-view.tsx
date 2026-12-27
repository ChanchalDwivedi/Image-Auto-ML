"use client";

import { useState, type FormEvent } from "react";
import { ChartNoAxesCombined, Cpu, Database, FileClock, HardDrive, Settings2, ShieldCheck, Workflow } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { dashboardRequest } from "@/lib/dashboard/client-api";

type ModuleRow = Record<string, string | number | boolean | null>;
type ModuleData = {
  items?: ModuleRow[];
  total?: number;
  page?: number;
  page_size?: number;
  status_counts?: Record<string, number>;
  summary?: Record<string, number | null>;
  architectures?: ModuleRow[];
  worker_available?: boolean | null;
  tracked_artifact_storage_bytes?: number;
  providers?: ModuleRow[];
  owner_configured?: boolean;
  gemini_model?: string | null;
  worker_concurrency?: number | null;
  retention_days?: Record<string, number>;
  editable?: boolean;
  message?: string;
};

const titles: Record<string, string> = {
  projects: "Project Management", jobs: "Jobs & Queue", resources: "Resource Monitoring",
  providers: "API & Providers", analytics: "Model Analytics", feedback: "Feedback",
  logs: "Logs & Audit", settings: "System Settings",
};
const statusFilters: Record<string, string[]> = {
  projects: ["draft", "queued", "processing", "completed", "partially_completed", "failed", "cancelled"],
  jobs: ["queued", "processing", "completed", "partially_completed", "failed", "cancelled", "deleted"],
  feedback: ["open", "triaged", "resolved"],
};
const feedbackCategories = ["general", "bug", "model", "dataset", "account", "other"];

function display(value: unknown) {
  if (value === null || value === undefined || value === "") return "Not measured";
  if (typeof value === "boolean") return value ? "Available" : "Unavailable";
  return String(value).replaceAll("_", " ");
}

function prettyDate(value: unknown) {
  if (typeof value !== "string") return "Date unavailable";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Date unavailable" : date.toLocaleString();
}

function formatBytes(value: unknown) {
  if (typeof value !== "number") return "Not measured";
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  if (value < 1024 * 1024 * 1024) return `${(value / (1024 * 1024)).toFixed(1)} MB`;
  return `${(value / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

function analyticsNumber(value: number | null | undefined) {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function AdminAnalytics({ data }: { data: ModuleData }) {
  const summary = data.summary ?? {};
  const totalRuns = analyticsNumber(summary.run_count) ?? 0;
  const successRate = analyticsNumber(summary.success_rate);
  const score = analyticsNumber(summary.average_macro_f1);
  const outcomeRows = [
    { key: "completed_count", label: "Completed", className: "is-complete" },
    { key: "partial_count", label: "Partial", className: "is-partial" },
    { key: "failed_count", label: "Failed", className: "is-failed" },
  ] as const;
  const scorePercent = score === null ? 0 : Math.max(0, Math.min(100, score * 100));

  return <div className="admin-analytics-layout">
    <div className="admin-insight-stat-grid">
      <article className="admin-insight-stat">
        <span className="admin-insight-stat-icon"><Workflow size={16} aria-hidden="true" /></span>
        <span className="admin-insight-stat-label">Total runs</span>
        <strong>{totalRuns}</strong>
        <small>Model processing runs</small>
      </article>
      <article className="admin-insight-stat">
        <span className="admin-insight-stat-icon"><ChartNoAxesCombined size={16} aria-hidden="true" /></span>
        <span className="admin-insight-stat-label">Benchmarks</span>
        <strong>{analyticsNumber(summary.benchmark_count) ?? 0}</strong>
        <small>Recorded evaluations</small>
      </article>
    </div>

    <section className="admin-insight-panel admin-outcomes-panel" aria-labelledby="admin-run-outcomes-heading">
      <div className="admin-insight-panel-heading"><h3 id="admin-run-outcomes-heading">Run outcomes</h3><span>{totalRuns} total {totalRuns === 1 ? "run" : "runs"}</span></div>
      <div className="admin-outcomes-content">
        <div className="admin-outcomes-ring-wrap">
          <div className="admin-outcomes-ring" style={{ background: `conic-gradient(var(--brand) ${successRate ?? 0}%, color-mix(in srgb, var(--brand) 12%, var(--surface)) 0)` }} role="img" aria-label={successRate === null ? "Success rate not measured" : `${successRate}% successful runs`}>
            <span>{successRate === null ? "—" : `${successRate}%`}</span>
            <small>{successRate === null ? "Not measured" : "Successful"}</small>
          </div>
        </div>
        <ul className="admin-outcome-list">
          {outcomeRows.map(({ key, label, className }) => {
            const count = analyticsNumber(summary[key]) ?? 0;
            const percent = totalRuns > 0 ? Math.round((count / totalRuns) * 100) : null;
            return <li className={className} key={key}><span className="admin-outcome-label"><i aria-hidden="true" />{label}<small>{percent === null ? "Not measured" : `${percent}% of runs`}</small></span><strong>{count}</strong></li>;
          })}
        </ul>
      </div>
      <p className="admin-insight-note">{totalRuns === 0 ? "No model processing runs have been recorded." : `${analyticsNumber(summary.completed_count) ?? 0} of ${totalRuns} runs completed successfully.`}</p>
    </section>

    <section className="admin-score-panel" aria-labelledby="admin-average-f1-heading">
      <span className="admin-insight-stat-icon"><ChartNoAxesCombined size={16} aria-hidden="true" /></span>
      <div className="admin-score-content">
        <div className="admin-score-heading"><div><h3 id="admin-average-f1-heading">Average Macro F1</h3><strong>{score === null ? "Not measured" : score.toFixed(4)}</strong></div>{score !== null && <span>{scorePercent.toFixed(0)}%</span>}</div>
        {score !== null && <div className="admin-score-track" role="progressbar" aria-label="Average Macro F1" aria-valuemin={0} aria-valuemax={1} aria-valuenow={Math.max(0, Math.min(1, score))}><span style={{ width: `${scorePercent}%` }} /></div>}
        <p>Average classification performance across evaluated results.</p>
      </div>
    </section>

    <section className="admin-architecture-section" aria-labelledby="admin-architecture-heading">
      <div className="admin-insight-panel-heading"><div><h3 id="admin-architecture-heading">Architecture results</h3><p>Performance breakdown by model architecture</p></div><span>{data.architectures?.length ?? 0} {data.architectures?.length === 1 ? "architecture" : "architectures"}</span></div>
      {data.architectures?.length ? <div className="admin-architecture-list">{data.architectures.map((item) => {
        const architectureScore = analyticsNumber(typeof item.average_macro_f1 === "number" ? item.average_macro_f1 : null);
        return <article className="admin-architecture-card" key={String(item.architecture)}>
          <div className="admin-architecture-card-heading"><span className="admin-insight-stat-icon"><ChartNoAxesCombined size={15} aria-hidden="true" /></span><div><strong>{display(item.architecture)}</strong><small>{display(item.evaluated_runs)} evaluated runs</small></div></div>
          <div className="admin-architecture-metrics">
            <div><span>Average Macro F1</span><strong>{architectureScore === null ? "Not measured" : architectureScore.toFixed(4)}</strong></div>
            <div><span>Median latency</span><strong>{item.average_latency_ms === null ? "Not measured" : `${display(item.average_latency_ms)} ms`}</strong></div>
            <div><span>Artifact size</span><strong>{formatBytes(item.average_artifact_bytes)}</strong></div>
          </div>
        </article>;
      })}</div> : <p className="admin-insight-empty">No evaluation benchmarks are available.</p>}
    </section>
  </div>;
}

function AdminResources({ data }: { data: ModuleData }) {
  const workerStatus = data.worker_available === null || data.worker_available === undefined
    ? "Not measured" : data.worker_available ? "Available" : "Unavailable";
  const storage = formatBytes(data.tracked_artifact_storage_bytes);
  const overview = data.worker_available === null || data.worker_available === undefined
    ? `Worker availability is not reported. Tracked artifact storage is ${storage}.`
    : `Processing worker is ${data.worker_available ? "available" : "unavailable"}, with ${storage} of tracked artifact storage.`;

  return <div className="admin-resource-layout">
    <div className="admin-resource-grid">
      <article className="admin-resource-card">
        <span className="admin-insight-stat-icon"><Cpu size={16} aria-hidden="true" /></span>
        <div className="admin-resource-title"><div><h3>Processing worker</h3><p>Worker availability status</p></div><span className={`admin-resource-state${data.worker_available === true ? " is-available" : data.worker_available === false ? " is-unavailable" : " is-unmeasured"}`}><i aria-hidden="true" />{workerStatus}</span></div>
        <strong className="admin-resource-value">{workerStatus}</strong>
        <div className="admin-resource-footer"><i aria-hidden="true" />{data.worker_available === true ? "Worker ready" : data.worker_available === false ? "Worker unavailable" : "Worker status not reported"}</div>
      </article>
      <article className="admin-resource-card">
        <span className="admin-insight-stat-icon"><HardDrive size={16} aria-hidden="true" /></span>
        <div className="admin-resource-title"><div><h3>Tracked artifact storage</h3><p>Total tracked artifact size</p></div></div>
        <strong className="admin-resource-value">{storage}</strong>
        <div className="admin-resource-footer"><i aria-hidden="true" />Storage tracked</div>
      </article>
    </div>
    <aside className="admin-resource-overview"><span className="admin-resource-overview-icon"><ChartNoAxesCombined size={15} aria-hidden="true" /></span><div><h3>Resource overview</h3><p>{overview}</p></div></aside>
  </div>;
}

function AdminLogs({ data }: { data: ModuleData }) {
  const items = data.items ?? [];
  const resourceTypes = new Set(items.map((item) => String(item.resource_type ?? "")).filter(Boolean));
  const readEvents = items.filter((item) => typeof item.action === "string" && item.action.endsWith(".read")).length;

  return <div className="admin-logs-layout">
    <div className="admin-insight-stat-grid admin-logs-summary">
      <article className="admin-insight-stat"><span className="admin-insight-stat-icon"><FileClock size={16} aria-hidden="true" /></span><span className="admin-insight-stat-label">Events in view</span><strong>{items.length}</strong><small>Current page</small></article>
      <article className="admin-insight-stat"><span className="admin-insight-stat-icon"><ShieldCheck size={16} aria-hidden="true" /></span><span className="admin-insight-stat-label">Total events</span><strong>{data.total ?? 0}</strong><small>Matching audit records</small></article>
      <article className="admin-insight-stat"><span className="admin-insight-stat-icon"><Database size={16} aria-hidden="true" /></span><span className="admin-insight-stat-label">Read events</span><strong>{readEvents}</strong><small>{resourceTypes.size} resource types in view</small></article>
    </div>
    <section className="admin-logs-section" aria-labelledby="admin-events-heading">
      <div className="admin-insight-panel-heading"><div><h3 id="admin-events-heading">Administrative activity</h3><p>Recorded system events and admin access</p></div><span>{items.length} visible</span></div>
      {items.length ? <ol className="admin-log-list">{items.map((item, index) => {
        const action = String(item.action ?? "");
        const isRead = action.endsWith(".read");
        return <li className="admin-log-item" key={String(item.event_id ?? `${action}-${index}`)}>
          <span className={`admin-log-marker${isRead ? " is-read" : ""}`} aria-hidden="true"><FileClock size={12} /></span>
          <article className="admin-log-card">
            <div className="admin-log-card-heading"><div><strong>{display(item.action)}</strong><span>{display(item.resource_type)}{item.resource_id ? ` · ${display(item.resource_id)}` : ""}</span></div><span className={`admin-log-kind${isRead ? " is-read" : ""}`}>{isRead ? "Read" : "Action"}</span></div>
            <div className="admin-log-meta"><span className="admin-log-actor"><i aria-hidden="true">{String(item.actor_name ?? "?").trim().slice(0, 1).toUpperCase() || "?"}</i>{display(item.actor_name)}</span><time dateTime={typeof item.created_at === "string" ? item.created_at : undefined}>{prettyDate(item.created_at)}</time></div>
            <details className="admin-log-details"><summary>Event metadata</summary><pre>{JSON.stringify(item.metadata ?? {}, null, 2)}</pre></details>
          </article>
        </li>;
      })}</ol> : <p className="admin-insight-empty">No audit events match this view.</p>}
      <div className="admin-logs-footer"><span><ShieldCheck size={13} aria-hidden="true" /> Administrative activity and audit trail</span><span>{items.length} of {data.total ?? 0} visible events</span></div>
    </section>
  </div>;
}

function AdminSettings({ data }: { data: ModuleData }) {
  const retentionLabels: Record<string, string> = {
    raw_datasets: "Raw datasets",
    model_artifacts: "Model artifacts",
    assistant_history: "Assistant history",
  };
  const retention = Object.entries(data.retention_days ?? {});
  const maxDays = Math.max(...retention.map(([, days]) => days), 0);

  return <div className="admin-settings-layout">
    <section className="admin-settings-section" aria-labelledby="admin-system-configuration-heading">
      <div className="admin-insight-panel-heading"><div><h3 id="admin-system-configuration-heading">System configuration</h3><p>AI configuration and processing resources</p></div><span><Settings2 size={14} aria-hidden="true" /></span></div>
      <div className="admin-settings-config-grid">
        <article className="admin-setting-card admin-setting-model"><span className="admin-insight-stat-icon"><ChartNoAxesCombined size={16} aria-hidden="true" /></span><div className="admin-setting-copy"><div><h4>AI model</h4><p>Gemini model selection</p></div><span className={`admin-setting-status${data.gemini_model ? " is-configured" : " is-unconfigured"}`}>{data.gemini_model ? "Selected" : "Not set"}</span></div><div className="admin-setting-value"><span>Selected model</span><strong>{display(data.gemini_model)}</strong></div></article>
        <article className="admin-setting-card"><span className="admin-insight-stat-icon"><Workflow size={16} aria-hidden="true" /></span><div className="admin-setting-copy"><div><h4>Worker concurrency</h4><p>Maximum simultaneous processing tasks</p></div><strong className="admin-setting-count">{analyticsNumber(data.worker_concurrency) ?? "—"}<small>tasks</small></strong></div></article>
      </div>
    </section>

    <section className="admin-settings-section admin-retention-section" aria-labelledby="admin-retention-heading">
      <div className="admin-insight-panel-heading"><div><h3 id="admin-retention-heading">Data retention</h3><p>Configured storage and data lifecycle policies</p></div><ShieldCheck size={14} aria-hidden="true" /></div>
      {retention.length ? <div className="admin-retention-list">{retention.map(([key, days]) => {
        const width = maxDays > 0 ? Math.max(0, Math.min(100, (days / maxDays) * 100)) : 0;
        return <article className="admin-retention-card" key={key}><span className="admin-insight-stat-icon"><Database size={15} aria-hidden="true" /></span><div className="admin-retention-copy"><strong>{retentionLabels[key] ?? display(key)}</strong><small>{key === "raw_datasets" ? "Collected training data" : key === "model_artifacts" ? "Generated model packages" : "Assistant conversation records"}</small><div className="admin-retention-track" role="progressbar" aria-label={`${retentionLabels[key] ?? display(key)} retention`} aria-valuemin={0} aria-valuemax={maxDays} aria-valuenow={days}><span style={{ width: `${width}%` }} /></div></div><strong className="admin-retention-value">{days}<small>days</small></strong></article>;
      })}</div> : <p className="admin-insight-empty">No retention periods are available.</p>}
      {data.editable === false && <p className="admin-settings-readonly"><ShieldCheck size={13} aria-hidden="true" /> Current platform defaults · Read-only overview</p>}
    </section>
  </div>;
}

function FeedbackItem({ item, onSaved }: { item: ModuleRow; onSaved: () => void }) {
  const [status, setStatus] = useState(String(item.status ?? "open"));
  const [category, setCategory] = useState(String(item.category ?? "general"));
  const [note, setNote] = useState(String(item.admin_note ?? ""));
  const mutation = useMutation({
    mutationFn: () => dashboardRequest(`admin/feedback/${encodeURIComponent(String(item.feedback_id))}`, {
      method: "PATCH", body: { status, category, admin_note: note },
    }),
    onSuccess: onSaved,
  });
  return <article className="admin-data-card"><div className="admin-data-card-head"><div><strong>{display(item.project_name)}</strong><span>{display(item.user_name)} · {display(item.user_email)}</span></div><span className="admin-role-badge">{display(item.status)}</span></div><p className="admin-feedback-quote">{display(item.comment)}</p><p className="admin-data-meta">{display(item.verdict)} · {display(item.rating)} stars · {display(item.architecture)} · {prettyDate(item.created_at)}</p><div className="admin-feedback-controls"><label>Status<select value={status} onChange={(event) => setStatus(event.target.value)}>{["open", "triaged", "resolved"].map((value) => <option value={value} key={value}>{display(value)}</option>)}</select></label><label>Category<select value={category} onChange={(event) => setCategory(event.target.value)}>{feedbackCategories.map((value) => <option value={value} key={value}>{display(value)}</option>)}</select></label><label className="admin-feedback-note">Internal note<textarea value={note} maxLength={1000} rows={2} onChange={(event) => setNote(event.target.value)} placeholder="Optional admin-only note" /></label><button className="admin-role-action" type="button" onClick={() => mutation.mutate()} disabled={mutation.isPending}>{mutation.isPending ? "Saving…" : "Save review"}</button></div>{mutation.isError && <p className="admin-role-error" role="alert">Feedback changes could not be saved.</p>}</article>;
}

export default function AdminModuleView({ slug }: { slug: string }) {
  const queryClient = useQueryClient();
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const canFilter = Boolean(statusFilters[slug]);
  const canSearch = canFilter || slug === "logs";
  const query = useQuery({
    queryKey: ["admin", slug, search, status, page],
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({ page: String(page), page_size: "25" });
      if (search) params.set("search", search);
      if (status) params.set("status", status);
      return dashboardRequest<ModuleData>(`admin/${encodeURIComponent(slug)}?${params.toString()}`, { signal });
    },
    retry: false,
  });
  const data = query.data;

  function applySearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSearch(searchInput.trim());
    setPage(1);
  }

  const insightIcon = slug === "analytics" ? ChartNoAxesCombined : slug === "resources" ? Cpu : slug === "logs" ? FileClock : slug === "settings" ? Settings2 : null;
  const InsightIcon = insightIcon;
  const insightDescription = slug === "analytics" ? "Monitor model performance and training outcomes." : slug === "resources" ? "Monitor worker availability and artifact storage." : slug === "logs" ? "Review administrative activity and resource access." : "Review model configuration, worker limits, and data retention.";
  return <section className="admin-data-page" data-admin-module={slug} aria-labelledby="admin-module-heading">{InsightIcon ? <header className="admin-insight-heading"><span className="admin-insight-heading-icon"><InsightIcon size={17} aria-hidden="true" /></span><div><p className="admin-insight-breadcrumb">Administration / {titles[slug]}</p><h2 id="admin-module-heading">{titles[slug] ?? "Admin module"}</h2><p>{insightDescription}</p></div></header> : <header className="app-page-head"><div><span className="eyebrow">Administration</span><h2 id="admin-module-heading">{titles[slug] ?? "Admin module"}</h2></div></header>}
    {canSearch && <div className="admin-module-filters"><form role="search" onSubmit={applySearch}><label htmlFor={`${slug}-search`}>Search {slug === "logs" ? "audit events" : titles[slug]?.toLowerCase()}</label><input id={`${slug}-search`} type="search" maxLength={100} value={searchInput} onChange={(event) => setSearchInput(event.target.value)} placeholder={slug === "logs" ? "Search actions, resources, or admins" : "Search records"} /><button className="app-button app-button-primary" type="submit">Search</button></form>{canFilter && <label>Status<select value={status} onChange={(event) => { setStatus(event.target.value); setPage(1); }}><option value="">All statuses</option>{statusFilters[slug].map((value) => <option value={value} key={value}>{display(value)}</option>)}</select></label>}</div>}
    {query.isPending ? <p className="admin-users-state" role="status">Loading {titles[slug]?.toLowerCase()}…</p> : query.isError ? <p className="admin-users-state" role="alert">This admin service could not load its data. <button type="button" onClick={() => void query.refetch()}>Retry</button></p> : data ? <>
      {data.status_counts && <div className="admin-status-summary">{Object.entries(data.status_counts).map(([key, value]) => <div key={key}><span>{display(key)}</span><strong>{value}</strong></div>)}</div>}
      {slug === "projects" && <>{data.items?.length ? <div className="admin-data-list">{data.items.map((item) => <article className="admin-data-card" key={String(item.project_id)}><div className="admin-data-card-head"><div><strong>{display(item.name)}</strong><span>{display(item.owner_name)} · {display(item.owner_email)}</span></div><span className="admin-role-badge">{display(item.status)}</span></div><div className="admin-data-metrics"><span>Jobs <strong>{display(item.job_count)}</strong></span><span>Tracked storage <strong>{formatBytes(item.storage_bytes)}</strong></span><span>Updated <strong>{prettyDate(item.updated_at)}</strong></span></div></article>)}</div> : <p className="admin-users-state">No projects match this view.</p>}</>}
      {slug === "jobs" && <>{data.items?.length ? <div className="admin-data-list">{data.items.map((item) => <article className="admin-data-card" key={String(item.job_id)}><div className="admin-data-card-head"><div><strong>{display(item.project_name)}</strong><span>{display(item.owner_name)} · {display(item.owner_email)}</span></div><span className="admin-role-badge">{display(item.status)}</span></div><div className="admin-data-metrics"><span>Stage <strong>{display(item.stage)}</strong></span><span>Attempt <strong>{display(item.attempt)}</strong></span><span>Progress <strong>{item.total_count ? `${display(item.completed_count)} / ${display(item.total_count)}` : "Indeterminate"}</strong></span><span>Created <strong>{prettyDate(item.created_at)}</strong></span>{item.error_code && <span>Failure code <strong>{display(item.error_code)}</strong></span>}</div></article>)}</div> : <p className="admin-users-state">No jobs match this view.</p>}</>}
      {slug === "analytics" && <AdminAnalytics data={data} />}
      {slug === "logs" && <AdminLogs data={data} />}
      {slug === "feedback" && <>{data.items?.length ? <div className="admin-data-list">{data.items.map((item) => <FeedbackItem key={String(item.feedback_id)} item={item} onSaved={() => void queryClient.invalidateQueries({ queryKey: ["admin", "feedback"] })} />)}</div> : <p className="admin-users-state">No feedback matches this view.</p>}</>}
      {slug === "resources" && <AdminResources data={data} />}
      {slug === "providers" && data.providers?.map((provider) => <article className="admin-data-card" key={String(provider.name)}><div className="admin-data-card-head"><div><strong>{display(provider.name)}</strong><span>{display(provider.model)}</span></div><span className="admin-role-badge">{provider.configured ? "Configured" : "Not configured"}</span></div></article>)}
      {slug === "settings" && <AdminSettings data={data} />}
      {typeof data.total === "number" && typeof data.page === "number" && typeof data.page_size === "number" && <div className="admin-user-pagination"><span>{data.total} records · Page {data.page} of {Math.max(1, Math.ceil(data.total / data.page_size))}</span><div><button type="button" onClick={() => setPage((value) => Math.max(1, value - 1))} disabled={page <= 1}>Previous</button><button type="button" onClick={() => setPage((value) => value + 1)} disabled={page * data.page_size >= data.total}>Next</button></div></div>}
    </> : null}
  </section>;
}
