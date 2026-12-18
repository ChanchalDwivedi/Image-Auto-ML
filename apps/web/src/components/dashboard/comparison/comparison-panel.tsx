"use client";

import { useMemo, useState } from "react";
import type { ComparisonContext, ComparisonMetric } from "./types";

type Props = {
  context?: ComparisonContext;
  metrics?: ComparisonMetric[];
  isLoading?: boolean;
  error?: string | null;
  onRetry?: () => void;
};

type SortKey = keyof Pick<ComparisonMetric, "model" | "accuracy" | "macro_f1" | "precision" | "recall" | "latency_ms" | "duration_seconds" | "artifact_size_bytes" | "score">;

function number(value: number | null, suffix = ""): string {
  return value === null || !Number.isFinite(value) ? "—" : `${value.toFixed(3)}${suffix}`;
}

function size(value: number | null): string {
  if (value === null || !Number.isFinite(value)) return "—";
  return `${(value / 1024 / 1024).toFixed(1)} MB`;
}

function cardValue(row: ComparisonMetric | null, key: string): string {
  if (!row) return "—";
  if (key === "latency_ms") return number(row.latency_ms, " ms");
  if (key === "artifact_size_bytes") return size(row.artifact_size_bytes);
  if (key === "score") return number(row.score);
  return number(row.accuracy);
}

export default function ComparisonPanel({ context, metrics, isLoading = false, error = null, onRetry }: Props) {
  const [sort, setSort] = useState<{ key: SortKey; direction: "asc" | "desc" }>({ key: "score", direction: "desc" });
  const rows = useMemo(() => metrics ?? [], [metrics]);
  const sorted = useMemo(() => [...rows].sort((a, b) => {
    const left = a[sort.key];
    const right = b[sort.key];
    if (left === null || left === undefined) return 1;
    if (right === null || right === undefined) return -1;
    const result = typeof left === "string" && typeof right === "string" ? left.localeCompare(right) : Number(left) - Number(right);
    return sort.direction === "asc" ? result : -result;
  }), [rows, sort]);
  const evaluated = rows.filter((row) => row.status === "evaluated");
  const best = (key: "score" | "accuracy" | "latency_ms" | "artifact_size_bytes") => evaluated.reduce<ComparisonMetric | null>((winner, row) => {
    if (!winner || row[key] === null) return winner ?? (row[key] === null ? null : row);
    if (winner[key] === null) return row;
    const higher = key === "score" || key === "accuracy";
    return (higher ? row[key]! > winner[key]! : row[key]! < winner[key]!) ? row : winner;
  }, null);
  const setSortKey = (key: SortKey) => setSort((current) => current.key === key ? { key, direction: current.direction === "asc" ? "desc" : "asc" } : { key, direction: "desc" });
  const sortLabel = (key: SortKey) => sort.key === key ? (sort.direction === "asc" ? " ↑" : " ↓") : "";

  return <section className="app-stack" aria-labelledby="comparison-heading">
    <div className="app-page-head"><div><span className="eyebrow">Evaluation comparison</span><h2 id="comparison-heading">Measured model results</h2><p className="app-muted">Only completed evaluations appear here. Missing measurements stay undefined.</p></div></div>
    {context ? <details className="app-panel"><summary>Benchmark context</summary><dl><div><dt>Project / run</dt><dd>{context.project_name} · {context.run_id}</dd></div><div><dt>Held-out test images</dt><dd>{context.test_size}</dd></div><div><dt>Classes</dt><dd>{context.class_count}</dd></div><div><dt>Hardware / precision</dt><dd>{context.hardware} · {context.precision}</dd></div><div><dt>Batch / threads</dt><dd>{context.batch_size} / {context.threads}</dd></div><div><dt>Warmup / timing runs</dt><dd>{context.warmup_runs} / {context.timing_runs}</dd></div></dl></details> : null}
    {isLoading ? <div className="app-state" role="status">Loading evaluation results…</div> : error ? <div className="app-state" role="alert">{error} {onRetry ? <button type="button" onClick={onRetry}>Retry</button> : null}</div> : !metrics?.length ? <div className="app-state" role="status">No evaluation results are available yet. Evaluation begins after terminal training jobs.</div> : <>
      <div className="app-grid app-grid-four" aria-label="Best result summaries">{[["Best overall", best("score"), "score"], ["Best accuracy", best("accuracy"), "accuracy"], ["Fastest", best("latency_ms"), "latency_ms"], ["Lightest", best("artifact_size_bytes"), "artifact_size_bytes"]].map(([label, row, key]) => <article className="app-panel" key={String(label)}><span className="panel-label">{String(label)}</span><h3>{(row as ComparisonMetric | null)?.model ?? "Undefined"}</h3><p>{cardValue(row as ComparisonMetric | null, String(key))}</p></article>)}</div>
      <div className="app-panel"><div className="app-table-wrap"><table><caption className="sr-only">Sortable evaluation comparison</caption><thead><tr>{([["model", "Model"], ["accuracy", "Accuracy"], ["macro_f1", "Macro F1"], ["precision", "Precision"], ["recall", "Recall"], ["latency_ms", "Latency"], ["duration_seconds", "Duration"], ["artifact_size_bytes", "Size"], ["score", "Overall score"]] as const).map(([key, label]) => <th scope="col" key={key}><button type="button" onClick={() => setSortKey(key)}>{label}{sortLabel(key)}</button></th>)}</tr></thead><tbody>{sorted.map((row) => <tr key={row.model}><th scope="row">{row.model}</th><td>{number(row.accuracy)}</td><td>{number(row.macro_f1)}</td><td>{number(row.precision)}</td><td>{number(row.recall)}</td><td>{number(row.latency_ms, " ms")}</td><td>{number(row.duration_seconds, " s")}</td><td>{size(row.artifact_size_bytes)}</td><td>{number(row.score)}</td></tr>)}</tbody></table></div></div>
      <div className="app-panel" aria-labelledby="metric-chart-heading"><h3 id="metric-chart-heading">Metric overview</h3><p className="app-muted">Bars show measured values on a 0–1 scale for accuracy, macro F1, precision, and recall. Latency and size remain in the table with units.</p><div className="comparison-bars">{sorted.filter((row) => row.status === "evaluated").map((row) => <div key={row.model}><strong>{row.model}</strong>{(["accuracy", "macro_f1", "precision", "recall"] as const).map((key) => <div className="comparison-bar-row" key={key}><span>{key.replace("_", " ")}</span><meter min="0" max="1" value={row[key] ?? 0}>{row[key] ?? "undefined"}</meter><span>{number(row[key])}</span></div>)}</div>)}</div></div>
    </>}
  </section>;
}
