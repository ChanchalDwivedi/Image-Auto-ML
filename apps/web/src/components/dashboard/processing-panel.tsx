"use client";

import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { dashboardRequest, displayStatus } from "@/lib/dashboard/client-api";

export type ProcessingStatus = { id: string; project_id: string; status: string; stage: string | null; completed_count: number | null; total_count: number | null; activity: string | null; elapsed_seconds: number | null; error_message?: string | null };
const TERMINAL = new Set(["completed", "failed", "cancelled", "partially_completed"]);

async function action(id: string, operation: "processing" | "cancel" | "retry") {
  const response = await fetch(`/dashboard/api/v1/projects/${encodeURIComponent(id)}/${operation}`, { method: "POST", headers: { "Content-Type": "application/json", "Idempotency-Key": crypto.randomUUID() }, credentials: "same-origin", cache: "no-store", body: "{}" });
  if (!response.ok) { let detail = "The processing request could not be completed."; try { detail = (await response.json() as { detail?: string }).detail ?? detail; } catch { /* safe generic error */ } throw new Error(detail); }
  return await response.json() as ProcessingStatus;
}

export default function ProcessingPanel({ id, projectStatus }: { id: string; projectStatus: string }) {
  const [live, setLive] = useState<ProcessingStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const query = useQuery({ queryKey: ["processing", id], queryFn: ({ signal }) => dashboardRequest<ProcessingStatus>(`projects/${encodeURIComponent(id)}/processing`, { signal }), refetchInterval: (q) => q.state.data && TERMINAL.has(q.state.data.status) ? false : 5000, retry: 1 });
  const status = live ?? query.data;
  const currentStatus = status?.status;
  const active = Boolean(status && !TERMINAL.has(status.status));
  useEffect(() => {
    if (!currentStatus) return;
    const eventName = currentStatus === "completed" ? "Results ready" : currentStatus === "failed" ? "Error" : currentStatus === "cancelled" ? "Inactive" : active ? "Processing" : null;
    if (eventName) window.dispatchEvent(new CustomEvent("viora:event", { detail: eventName }));
  }, [active, currentStatus]);
  useEffect(() => { if (!status?.id || !active) return; const source = new EventSource(`/dashboard/api/v1/projects/${encodeURIComponent(id)}/processing/stream`); const handler = (event: MessageEvent<string>) => { try { setLive(JSON.parse(event.data) as ProcessingStatus); } catch { /* ignore malformed event */ } }; source.addEventListener("processing", handler); source.onerror = () => source.close(); return () => source.close(); }, [active, id, status?.id]);
  const run = async (operation: "processing" | "cancel" | "retry") => { setError(null); setPending(true); try { setLive(await action(id, operation)); await query.refetch(); } catch (value) { setError(value instanceof Error ? value.message : "The request failed. Try again."); } finally { setPending(false); } };
  const counts = status?.completed_count !== null && status?.total_count !== null && status ? `${status.completed_count} of ${status.total_count} completed` : "Counts will appear as work is recorded.";
  return <section className="app-panel" aria-labelledby="processing-heading"><div className="app-page-head"><div><span className="eyebrow">Processing</span><h2 id="processing-heading">{status ? displayStatus(status.status) : displayStatus(projectStatus)}</h2></div>{!status || status.status === "draft" ? <button type="button" onClick={() => void run("processing")} disabled={pending} className="button-primary">{pending ? "Starting…" : "Start Processing"}</button> : null}{status && active ? <button type="button" onClick={() => void run("cancel")} disabled={pending} className="button-secondary">Cancel</button> : null}{status && (status.status === "failed" || status.status === "cancelled") ? <button type="button" onClick={() => void run("retry")} disabled={pending} className="button-secondary">Retry</button> : null}</div>{query.isPending && !status ? <p role="status" className="app-muted">Loading processing status…</p> : null}{query.isError && !status ? <p role="alert">Processing status is unavailable. <button type="button" onClick={() => query.refetch()}>Retry</button></p> : null}{error ? <p role="alert" className="app-error">{error}</p> : null}{status ? <div aria-live="polite"><p>{status.stage ? `Stage: ${displayStatus(status.stage)}` : "Waiting for a recorded stage."}</p><p>{counts}</p><p>{status.elapsed_seconds === null ? "Elapsed time unavailable." : `Elapsed: ${Math.floor(status.elapsed_seconds / 60)}m ${status.elapsed_seconds % 60}s`}</p><p>{status.activity ? status.activity : "Activity will appear as work is recorded."}</p>{status.error_message ? <p role="alert" className="app-error">{status.error_message}</p> : null}</div> : <p className="app-muted">No processing job has been recorded.</p>}</section>;
}
