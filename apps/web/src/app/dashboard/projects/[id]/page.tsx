"use client";

import { use } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Illustration } from "@/components/illustration";
import { dashboardRequest, displayDate, displayStatus } from "@/lib/dashboard/client-api";
import type { ProjectDetail } from "@/lib/dashboard/types";
import ProcessingPanel from "@/components/dashboard/processing-panel";
import ComparisonPanel from "@/components/dashboard/comparison/comparison-panel";
import type { ComparisonContext, ComparisonMetric } from "@/components/dashboard/comparison/types";
import LifecycleActions from "@/components/dashboard/lifecycle-actions";

type EvaluationApi = { id: string; dataset_id: string; test_size: number; hardware: Record<string, unknown>; models: Array<{ model: string; accuracy: number | null; macro_precision: number | null; macro_recall: number | null; weighted_precision: number | null; weighted_recall: number | null; macro_f1: number | null; weighted_f1: number | null; latency_ms: number | null; end_to_end_latency_ms: number | null; duration_seconds: number | null; artifact_size_bytes: number | null; score: number | null; benchmark_context: Record<string, unknown> }> };

export default function ProjectDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const project = useQuery({ queryKey: ["project", id], queryFn: ({ signal }) => dashboardRequest<ProjectDetail>(`projects/${encodeURIComponent(id)}`, { signal }), retry: 1 });
  const evaluation = useQuery({ queryKey: ["evaluation", id], queryFn: ({ signal }) => dashboardRequest<EvaluationApi>(`projects/${encodeURIComponent(id)}/evaluation/latest`, { signal }), retry: false });
  const comparisonMetrics: ComparisonMetric[] | undefined = evaluation.data?.models.map((model) => ({ model: model.model, status: "evaluated", accuracy: model.accuracy, macro_f1: model.macro_f1, weighted_f1: model.weighted_f1, precision: model.macro_precision, recall: model.macro_recall, latency_ms: model.latency_ms, duration_seconds: model.duration_seconds, artifact_size_bytes: model.artifact_size_bytes, score: model.score }));
  const comparisonContext: ComparisonContext | undefined = evaluation.data ? { project_name: project.data?.name ?? "Project", run_id: evaluation.data.id, class_count: project.data?.class_count ?? 0, test_size: evaluation.data.test_size, hardware: String(evaluation.data.hardware.hardware ?? "Unknown"), precision: String(evaluation.data.hardware.precision ?? "Unknown"), batch_size: Number(evaluation.data.hardware.batch_size ?? 1), threads: Number(evaluation.data.hardware.threads ?? 1), warmup_runs: Number(evaluation.data.hardware.warmup_runs ?? 0), timing_runs: Number(evaluation.data.hardware.timing_runs ?? 0) } : undefined;
  return <div className="app-stack"><Link href="/dashboard/projects">← My Projects</Link>
    {project.isPending ? <div className="app-state" role="status"><Illustration className="state-illustration state-illustration-small" src="/illustrations/preparing-dataset.svg" alt="" />Loading project…</div> : project.isError ?
      <div className="app-state" role="alert"><Illustration className="state-illustration state-illustration-small" src="/illustrations/access-denied.svg" alt="" />Project unavailable or could not be loaded. <button type="button" onClick={() => project.refetch()}>Retry</button></div> :
      <><div className="app-page-head"><div><span className="eyebrow">Project</span><h1>{project.data.name}</h1><p>Status: {displayStatus(project.data.status)}</p></div></div>
        <LifecycleActions id={id} name={project.data.name} status={project.data.status} revision={project.data.revision} />
        <ProcessingPanel id={id} projectStatus={project.data.status} />
        <ComparisonPanel context={comparisonContext} metrics={comparisonMetrics} isLoading={evaluation.isPending} error={evaluation.isError ? "Evaluation is not available yet." : null} onRetry={() => void evaluation.refetch()} />
        <section className="app-panel"><h2>Details</h2><dl><div><dt>Created</dt><dd>{displayDate(project.data.created_at)}</dd></div><div><dt>Updated</dt><dd>{displayDate(project.data.updated_at)}</dd></div><div><dt>Architectures</dt><dd>{project.data.architectures?.join(", ") || "Not selected yet"}</dd></div><div><dt>Completed models</dt><dd>{project.data.completed_models ?? "Not tracked yet"}</dd></div><div><dt>Progress</dt><dd>{project.data.progress_percent === null ? "No total recorded" : `${project.data.progress_percent}%`}</dd></div></dl></section>
        <section className="app-panel"><h2>Classes</h2>{project.data.classes.length ? <ul>{project.data.classes.map((item) => <li key={item.id}><strong>{item.name}</strong>{item.description && <p>{item.description}</p>}</li>)}</ul> : <p className="app-muted">No classes recorded.</p>}</section></>}
  </div>;
}
