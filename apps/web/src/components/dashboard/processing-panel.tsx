"use client";

import { useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, Check, LoaderCircle } from "lucide-react";
import { DashboardApiError, dashboardRequest } from "@/lib/dashboard/client-api";

export type ProcessingStatus = {
  id: string; project_id: string; status: string; stage: string | null; error_code?: string | null;
  updated_at: string;
};
type ProcessingEvent = { stage: string };
type ProcessingEvents = { events: ProcessingEvent[]; next_after: number };
type Step = { id: string; label: string };

const TERMINAL = new Set(["completed", "failed", "cancelled", "partially_completed"]);
const STEPS: Step[] = [
  { id: "submitted", label: "Queued" },
  { id: "collect", label: "Collect" },
  { id: "prepare", label: "Prepare" },
  { id: "train", label: "Train" },
  { id: "evaluate", label: "Complete" },
];
const STAGE_STEP: Record<string, number> = {
  queued: 0, dispatch_pending: 0, discovering_relevant_images: 1, downloading_images: 1,
  validating_image_quality: 2, checking_class_relevance: 2, removing_duplicates: 2,
  balancing_dataset: 2, preparing_dataset_splits: 2, dataset_preparation_completed: 3,
  training_epoch: 3, training_completed: 4, evaluation_completed: 4,
};

function stepForStage(stage: string | null | undefined, events: ProcessingEvent[]) {
  if (stage && STAGE_STEP[stage] !== undefined) return STAGE_STEP[stage];
  if (stage === "failed" || stage === "cancelled" || stage === "reconciliation") {
    for (const event of [...events].reverse()) if (STAGE_STEP[event.stage] !== undefined) return STAGE_STEP[event.stage];
    return 1;
  }
  return 0;
}

function customerStatus(value: string) {
  switch (value) {
    case "queued": case "dispatch_pending": return "Queued";
    case "processing": return "In progress";
    case "completed": return "Complete";
    case "partially_completed": return "Ready with partial results";
    case "failed": return "Needs another try";
    case "cancelled": return "Stopped";
    case "draft": return "Draft";
    default: return "In progress";
  }
}

function cancellationRequested(status: ProcessingStatus | null | undefined) {
  return status?.status === "queued" && status.stage === "cancel_requested"
    || status?.status === "processing" && status.stage === "cancel_requested";
}

function customerFailureMessage(errorCode: string | null | undefined) {
  return errorCode === "insufficient_images"
    ? "We couldn’t find enough suitable images for every class. Try again later or update your class descriptions."
    : "We couldn’t complete this run. Please try again shortly.";
}

async function action(id: string, operation: "processing" | "cancel" | "retry") {
  const path = operation === "processing" ? "processing" : `processing/${operation}`;
  const response = await fetch(`/dashboard/api/v1/projects/${encodeURIComponent(id)}/${path}`, {
    method: "POST", headers: { "Content-Type": "application/json", "Idempotency-Key": crypto.randomUUID() },
    credentials: "same-origin", cache: "no-store", body: "{}",
  });
  if (!response.ok) {
    throw new DashboardApiError(response.status);
  }
  return await response.json() as ProcessingStatus;
}

export default function ProcessingPanel({ id, projectStatus, onComplete }: { id: string; projectStatus: string; onComplete?: (status: ProcessingStatus) => void | Promise<void> }) {
  const [live, setLive] = useState<ProcessingStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [noticeDismissed, setNoticeDismissed] = useState(false);
  const routedCompletedJob = useRef<string | null>(null);
  const query = useQuery({
    queryKey: ["processing", id],
    queryFn: ({ signal }) => dashboardRequest<ProcessingStatus>(`projects/${encodeURIComponent(id)}/processing`, { signal }),
    refetchInterval: (current) => current.state.data && TERMINAL.has(current.state.data.status) ? false : 5000,
    retry: 1,
  });
  const refetchStatus = query.refetch;
  const status = live && (!query.data || Date.parse(live.updated_at) >= Date.parse(query.data.updated_at)) ? live : query.data;
  const active = Boolean(status && !TERMINAL.has(status.status));
  const events = useQuery({
    queryKey: ["processing", "events", id],
    queryFn: ({ signal }) => dashboardRequest<ProcessingEvents>(`projects/${encodeURIComponent(id)}/processing/events?after=0`, { signal }),
    enabled: Boolean(status?.id), refetchInterval: active ? 5000 : false, retry: 1,
  });
  const currentStep = useMemo(() => stepForStage(status?.stage, events.data?.events ?? []), [events.data, status?.stage]);
  const cancelling = cancellationRequested(status);

  useEffect(() => {
    if (!status?.id || !active) return;
    const source = new EventSource(`/dashboard/api/v1/projects/${encodeURIComponent(id)}/processing/stream`);
    const handler = (event: MessageEvent<string>) => {
      try { setLive(JSON.parse(event.data) as ProcessingStatus); } catch { /* Ignore malformed event data and keep polling. */ }
    };
    const terminalHandler = handler;
    source.addEventListener("processing", handler);
    source.addEventListener("terminal", terminalHandler);
    source.onerror = () => {
      source.close();
      // Keep navigation tied to the durable job record even if a proxy or
      // network closes the event stream during a stage transition.
      void refetchStatus();
    };
    return () => source.close();
  }, [active, id, refetchStatus, status?.id]);

  useEffect(() => {
    if (!onComplete || !status || !["completed", "partially_completed"].includes(status.status) || routedCompletedJob.current === status.id) return;
    routedCompletedJob.current = status.id;
    void onComplete(status);
  }, [onComplete, status]);

  async function run(operation: "processing" | "cancel" | "retry") {
    setError(null); setNoticeDismissed(false); setPending(true);
    try { setLive(await action(id, operation)); await Promise.all([query.refetch(), events.refetch()]); }
    catch { setError("We couldn’t update your project just now. Please try again shortly."); }
    finally { setPending(false); }
  }

  const isDone = (index: number) => status?.status === "completed" || status?.status === "partially_completed"
    ? index <= 4 : index < currentStep;
  const showStart = !status || status.status === "draft";
  const progressText = status?.status === "completed" ? "Processing complete"
    : status?.status === "partially_completed" ? "Processing finished with partial results"
    : status?.status === "failed" ? "Processing couldn’t finish"
    : status?.status === "cancelled" ? "Processing was cancelled"
    : `Step ${currentStep + 1} of ${STEPS.length}`;
  const progressWidth = status?.status === "completed" || status?.status === "partially_completed"
    ? 80 : Math.max(0, Math.min(currentStep, STEPS.length - 1)) / (STEPS.length - 1) * 80;
  const stepperStyle = { "--processing-progress": `${progressWidth}%` } as CSSProperties;

  return <section className="app-panel processing-panel" aria-labelledby="processing-heading">
    <div className="processing-heading-row"><div><span className="eyebrow">Live progress</span><h2 id="processing-heading">{customerStatus(status?.status ?? projectStatus)}</h2></div>
      <div className="processing-actions">{showStart ? <button type="button" onClick={() => void run("processing")} disabled={pending} className="button-primary">{pending ? "Starting…" : "Start Processing"}</button> : null}{status && active ? <button type="button" onClick={() => void run("cancel")} disabled={pending || cancelling} className="button-secondary">{cancelling ? "Cancelling…" : pending ? "Updating…" : "Cancel"}</button> : null}{status && (status.status === "failed" || status.status === "cancelled") ? <button type="button" onClick={() => void run("retry")} disabled={pending} className="button-primary">{pending ? "Retrying…" : "Retry processing"}</button> : null}</div>
    </div>
    {query.isPending && !status ? <p role="status" className="app-muted">Loading live processing status…</p> : null}
    {status ? <>
      <div className="processing-progress-summary"><strong>{cancelling ? "Stopping processing…" : progressText}</strong><span>{cancelling ? "Cancellation requested" : active ? "In progress" : status.status === "completed" || status.status === "partially_completed" ? "Complete" : ""}</span></div>
      <div className="processing-stepper-shell">
      <span className="sr-only" role="progressbar" aria-label="Project processing stages" aria-valuemin={0} aria-valuemax={STEPS.length} aria-valuenow={status.status === "completed" || status.status === "partially_completed" ? STEPS.length : currentStep} aria-valuetext={`${progressText}${active ? `, ${STEPS[currentStep].label} in progress` : ""}`} />
      <ol className="processing-stepper" aria-label="Processing stages" style={stepperStyle}>
        {STEPS.map((step, index) => {
          const done = isDone(index);
          const current = index === currentStep && active;
          const failed = index === currentStep && (status.status === "failed" || status.status === "cancelled");
          const Icon = done ? Check : current ? LoaderCircle : failed ? AlertTriangle : null;
          return <li key={step.id} className={done ? "is-complete" : current ? "is-current" : failed ? "is-failed" : "is-upcoming"}>
            <span className="processing-step-control" aria-current={current ? "step" : undefined}>
              <span className="processing-step-icon">{Icon ? <Icon size={18} aria-hidden="true" /> : <span className="processing-step-number" aria-hidden="true">{index + 1}</span>}</span><span className="processing-step-label">{step.label}</span>
            </span>
          </li>;
        })}
      </ol>
      </div>
    </> : <p className="app-muted">No processing job has been recorded yet.</p>}
    {(error || query.isError && !status) && !noticeDismissed ? <div className="app-dialog-backdrop" role="presentation"><section className="app-dialog" role="alertdialog" aria-modal="true" aria-labelledby="processing-notice-title" aria-describedby="processing-notice-message"><h2 id="processing-notice-title">{error ? "Couldn’t update your project" : "Live progress is unavailable"}</h2><p id="processing-notice-message">{error ?? "We can’t load your progress right now. Please try again."}</p><div className="app-actions"><button type="button" className="app-button app-button-primary" onClick={() => { setError(null); setNoticeDismissed(true); if (query.isError) void query.refetch(); }}>OK</button></div></section></div> : null}
    {status?.status === "failed" && !noticeDismissed && !error ? <div className="app-dialog-backdrop" role="presentation"><section className="app-dialog" role="alertdialog" aria-modal="true" aria-labelledby="processing-failed-title" aria-describedby="processing-failed-message"><h2 id="processing-failed-title">Processing couldn’t finish</h2><p id="processing-failed-message">{customerFailureMessage(status.error_code)}</p><div className="app-actions"><button type="button" className="app-button" onClick={() => setNoticeDismissed(true)}>Close</button><button type="button" className="app-button app-button-primary" disabled={pending} onClick={() => void run("retry")}>{pending ? "Retrying…" : "Retry processing"}</button></div></section></div> : null}
  </section>;
}
