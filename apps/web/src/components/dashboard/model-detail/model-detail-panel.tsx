"use client";

import { useMemo, useState } from "react";
import { ArrowLeft, ArrowRight, Sparkles } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import type { ModelDetailData } from "./types";
import { PlaygroundPanel } from "@/components/dashboard/playground/playground-panel";
import ExportPanel from "@/components/dashboard/exports/export-panel";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import { ARCHITECTURES } from "@/lib/wizard/validation";
import { ModelCharts } from "./model-charts";

const tabs = ["Overview", "Training", "Confusion", "Class metrics", "Dataset", "Technical"] as const;
type Tab = typeof tabs[number];
const fmt = (value: number | null, digits = 3) => value === null || !Number.isFinite(value) ? "—" : value.toFixed(digits);

function ConfusionPanel({ architecture, accuracy, confusion }: {
  architecture: string;
  accuracy: number | null;
  confusion: ModelDetailData["confusion"];
}) {
  if (!confusion) return <section className="model-confusion-card"><h2>Confusion Matrix</h2><p className="app-muted">No confusion matrix was recorded for {architecture}.</p></section>;

  const labels = confusion.labels;
  const matrix = confusion.raw;
  const total = matrix.reduce((sum, row) => sum + row.reduce((rowSum, value) => rowSum + (Number.isFinite(value) ? value : 0), 0), 0);
  const correct = matrix.reduce((sum, row, index) => sum + (Number.isFinite(row[index]) ? row[index] : 0), 0);
  const errors = Math.max(0, total - correct);
  const measuredAccuracy = accuracy !== null && Number.isFinite(accuracy) ? accuracy : total > 0 ? correct / total : null;
  const percentAt = (row: number, column: number) => {
    const normalized = confusion.normalized[row]?.[column];
    if (typeof normalized === "number" && Number.isFinite(normalized)) return normalized;
    const rowTotal = matrix[row]?.reduce((sum, value) => sum + (Number.isFinite(value) ? value : 0), 0) ?? 0;
    return rowTotal ? (matrix[row]?.[column] ?? 0) / rowTotal : 0;
  };

  return <section className="model-confusion-card" aria-labelledby="confusion-matrix-heading">
    <header className="model-confusion-heading">
      <div><h2 id="confusion-matrix-heading">Confusion Matrix</h2><p>{architecture} · Model evaluation</p></div>
      {total > 0 && errors === 0 ? <span className="model-confusion-perfect">Perfect score</span> : null}
    </header>
    <div className="model-confusion-summary">
      <article><span>Accuracy</span><strong>{measuredAccuracy === null ? "—" : `${(measuredAccuracy * 100).toFixed(0)}%`}</strong></article>
      <article><span>Correct</span><strong>{total ? `${correct}/${total}` : "—"}</strong></article>
      <article><span>Errors</span><strong>{total ? String(errors) : "—"}</strong></article>
    </div>
    <p className="model-confusion-predicted-label">Predicted class</p>
    <div className="model-confusion-layout">
      <span className="model-confusion-actual-label">Actual class</span>
      <div className="model-confusion-table-wrap">
        <table className="model-confusion-table" aria-label={`${architecture} confusion matrix`}>
          <thead><tr><th scope="col">Actual / predicted</th>{labels.map((label) => <th scope="col" key={label}>{label}</th>)}</tr></thead>
          <tbody>{labels.map((label, row) => <tr key={label}>
            <th scope="row">{label}</th>
            {labels.map((predicted, column) => <td key={predicted}>
              <div className={`model-confusion-cell${row === column ? " model-confusion-cell--correct" : ""}`}>
                <strong>{matrix[row]?.[column] ?? 0}</strong>
                <span>{(percentAt(row, column) * 100).toFixed(0)}%</span>
              </div>
            </td>)}
          </tr>)}</tbody>
        </table>
      </div>
    </div>
    <div className="model-confusion-legend"><span><i className="model-confusion-legend-correct" />Correct prediction</span><span><i className="model-confusion-legend-error" />Misclassification</span></div>
    <footer className="model-confusion-note">
      <strong>{errors === 0 && total > 0 ? "All samples classified correctly" : `${errors} samples misclassified`}</strong>
      <p>{total ? `${labels.length} classes evaluated across ${total} test samples.` : "No test samples were recorded."}</p>
    </footer>
  </section>;
}

function ClassMetricsPanel({ architecture, model, classes }: {
  architecture: string;
  model: ModelDetailData["model"];
  classes: ModelDetailData["classes"];
}) {
  const summary = [
    { label: "Precision", value: model.macro_precision },
    { label: "Recall", value: model.macro_recall },
    { label: "F1 Score", value: model.macro_f1 },
  ];
  const shownPercent = (value: number | null) => value === null || !Number.isFinite(value) ? "—" : `${(value * 100).toFixed(0)}%`;
  const barValue = (value: number | null) => value === null || !Number.isFinite(value) ? 0 : Math.max(0, Math.min(100, value * 100));

  if (!classes.length) return <section className="model-class-metrics" aria-labelledby="class-metrics-heading">
    <header className="model-class-metrics-heading"><span className="model-class-metrics-icon" aria-hidden="true">▦</span><div><h2 id="class-metrics-heading">Class Metrics</h2><p>{architecture} · Performance on the held-out test split</p></div></header>
    <p className="app-muted">No class metrics were recorded for this architecture.</p>
  </section>;

  return <section className="model-class-metrics" aria-labelledby="class-metrics-heading">
    <header className="model-class-metrics-heading"><span className="model-class-metrics-icon" aria-hidden="true">▦</span><div><h2 id="class-metrics-heading">Class Metrics</h2><p>{architecture} · Performance on the held-out test split</p></div></header>
    <div className="model-class-summary" aria-label="Macro average metrics">{summary.map((item) => <article key={item.label}>
      <span>{item.label}</span><strong>{shownPercent(item.value)}</strong>
      <div className="model-class-summary-track" role="progressbar" aria-label={`${item.label} macro average`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={barValue(item.value)}><i style={{ width: `${barValue(item.value)}%` }} /></div>
    </article>)}</div>
    <div className="model-class-list">{classes.map((item) => <article className="model-class-card" key={item.label}>
      <header><span className="model-class-mark" aria-hidden="true">{item.label.trim().charAt(0).toUpperCase() || "•"}</span><div className="model-class-identity"><strong>{item.label}</strong><small>Support: {item.support} {item.support === 1 ? "sample" : "samples"}</small></div>
        <div className="model-class-f1"><strong>{fmt(item.f1)}</strong><small>F1 score</small></div></header>
      {[{ label: "Precision", value: item.precision }, { label: "Recall", value: item.recall }, { label: "F1 Score", value: item.f1 }].map((entry) => <div className="model-class-metric-row" key={entry.label}>
        <span>{entry.label}</span><div className="model-class-metric-track" role="progressbar" aria-label={`${item.label} ${entry.label}`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={barValue(entry.value)}><i style={{ width: `${barValue(entry.value)}%` }} /></div><strong>{fmt(entry.value)}</strong>
      </div>)}
    </article>)}</div>
  </section>;
}

function DatasetPanel({ architecture, dataset }: {
  architecture: string;
  dataset: ModelDetailData["dataset"];
}) {
  const classCounts = Object.entries(dataset.counts).filter(([, value]) => typeof value === "number" && Number.isFinite(value) && value >= 0);
  const totalSamples = classCounts.reduce((sum, [, value]) => sum + (value ?? 0), 0);
  const splitItems = [
    { key: "train", label: "Training", color: "training" },
    { key: "test", label: "Testing", color: "testing" },
    { key: "validation", label: "Validation", color: "validation" },
  ].map((item) => ({ ...item, value: dataset.splits[item.key] ?? 0 }));
  const splitTotal = splitItems.reduce((sum, item) => sum + (Number.isFinite(item.value) ? Math.max(0, item.value) : 0), 0);
  const percent = (value: number, total: number) => total > 0 ? Math.max(0, value / total * 100) : 0;
  const balanced = classCounts.length > 1 && new Set(classCounts.map(([, value]) => value)).size === 1;

  return <section className="model-dataset-card" aria-labelledby="dataset-summary-heading">
    <header className="model-dataset-heading"><span className="model-dataset-icon" aria-hidden="true">▤</span><div><h2 id="dataset-summary-heading">Dataset Summary</h2><p>{architecture} · Dataset overview</p></div></header>
    {dataset.expired ? <p className="model-dataset-expired" role="status">Raw dataset content expired; retained aggregate statistics remain available.</p> : null}
    <div className="model-dataset-totals">
      <article><span>Total samples</span><strong>{totalSamples || "—"}</strong></article>
      <article><span>Total classes</span><strong>{classCounts.length.toString().padStart(2, "0")}</strong></article>
    </div>
    <section className="model-dataset-distribution" aria-labelledby="dataset-distribution-heading">
      <header><h3 id="dataset-distribution-heading">Class distribution</h3>{balanced ? <span>Balanced dataset</span> : null}</header>
      {classCounts.length ? <div className="model-dataset-class-grid">{classCounts.map(([label, count], index) => {
        const amount = count ?? 0;
        return <article key={label}>
          <header><span className={`model-dataset-class-mark model-dataset-class-mark--${index % 4}`} aria-hidden="true">{label.trim().charAt(0).toUpperCase() || "•"}</span><strong>{label}</strong></header>
          <div className="model-dataset-class-count"><strong>{amount}</strong><span>samples</span><small>{percent(amount, totalSamples).toFixed(0)}%</small></div>
          <div className="model-dataset-class-track" role="progressbar" aria-label={`${label} share of dataset`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent(amount, totalSamples)}><i style={{ width: `${percent(amount, totalSamples)}%` }} /></div>
        </article>;
      })}</div> : <p className="app-muted">No class counts were recorded for this dataset.</p>}
    </section>
    <section className="model-dataset-splits" aria-labelledby="dataset-splits-heading">
      <h3 id="dataset-splits-heading">Dataset splits</h3>
      {splitTotal > 0 ? <>
        <div className="model-dataset-split-bar" role="img" aria-label={splitItems.map((item) => `${item.label}: ${item.value} samples, ${percent(item.value, splitTotal).toFixed(0)} percent`).join("; ")}>{splitItems.map((item) => item.value > 0 ? <span key={item.key} className={`model-dataset-split-segment model-dataset-split-segment--${item.color}`} style={{ width: `${percent(item.value, splitTotal)}%` }}>{percent(item.value, splitTotal).toFixed(0)}%</span> : null)}</div>
        <div className="model-dataset-split-legend">{splitItems.map((item) => <article key={item.key}><span className={`model-dataset-split-dot model-dataset-split-dot--${item.color}`} /><span>{item.label}</span><strong>{item.value}</strong><small>samples</small></article>)}</div>
      </> : <p className="app-muted">No split counts were recorded for this dataset.</p>}
    </section>
    <section className="model-dataset-information" aria-labelledby="dataset-information-heading">
      <h3 id="dataset-information-heading">Dataset information</h3>
      <dl><div><dt><span aria-hidden="true">▧</span> Image dimensions</dt><dd>{dataset.dimensions || "Not specified"}</dd></div><div><dt><span aria-hidden="true">◉</span> Data source</dt><dd>{dataset.source || "Not specified"}</dd></div><div><dt><span aria-hidden="true">▤</span> License</dt><dd>{dataset.license || "Not specified"}</dd></div></dl>
    </section>
  </section>;
}

function TechnicalPanel({ architecture, technical }: {
  architecture: string;
  technical: ModelDetailData["technical"];
}) {
  const inputSize = technical.preprocess.input_size;
  const resolution = Array.isArray(inputSize) && inputSize.length >= 2 && inputSize.slice(0, 2).every((value) => typeof value === "number" && Number.isFinite(value))
    ? `${inputSize[0]} × ${inputSize[1]}` : "Not specified";
  const readText = (value: unknown) => typeof value === "string" || typeof value === "number" ? String(value) : "Not specified";
  const readNumberList = (value: unknown) => Array.isArray(value) && value.length >= 3 && value.slice(0, 3).every((item) => typeof item === "number" && Number.isFinite(item))
    ? value.slice(0, 3) as number[] : null;
  const mean = readNumberList(technical.preprocess.normalization_mean);
  const deviation = readNumberList(technical.preprocess.normalization_std);
  const weightsEnum = readText(technical.preprocess.weights_enum);
  const weightVersion = readText(technical.preprocess.weight_version);
  const configValue = (key: string) => readText(technical.config[key]);
  const retentionDate = technical.retention && Number.isFinite(Date.parse(technical.retention))
    ? new Date(technical.retention).toLocaleString(undefined, { dateStyle: "long", timeStyle: "short", timeZone: "UTC" })
    : "Not specified";
  const rawMetadata = { preprocess: technical.preprocess, class_map: technical.class_map, config: technical.config, hardware: technical.hardware, versions: technical.versions };

  return <section className="model-technical-card" aria-labelledby="technical-details-heading">
    <header className="model-technical-heading"><span className="model-technical-icon" aria-hidden="true">⌘</span><div><h2 id="technical-details-heading">Technical Details</h2><p>Model architecture &amp; configuration</p></div></header>
    <section className="model-technical-identity"><header><span className="model-technical-model-mark" aria-hidden="true">◉</span><div><strong>{architecture}</strong><small>{technical.framework ?? "Framework not specified"}</small></div></header>
      <div className="model-technical-highlights"><article><span>Input resolution</span><strong>{resolution}</strong><small>Pixels</small></article><article><span>Weight license</span><strong>{readText(technical.preprocess.weight_license)}</strong><small>{readText(technical.preprocess.weight_license) === "Not specified" ? "License not specified" : `${readText(technical.preprocess.weight_license)} license`}</small></article></div>
    </section>
    <section className="model-technical-section" aria-labelledby="training-configuration-heading"><h3 id="training-configuration-heading">Training configuration</h3>
      <dl className="model-technical-rows"><div><dt>Framework</dt><dd>{technical.framework ?? "Not specified"}</dd></div><div><dt>Training weights</dt><dd>{technical.weights ?? (weightsEnum === "Not specified" ? "Not specified" : weightsEnum)}</dd></div><div><dt>Transfer learning</dt><dd>{technical.transfer_learning ?? (weightsEnum === "Not specified" ? "Not specified" : "Pretrained weights with fine-tuning")}</dd></div><div><dt>Random seed</dt><dd>{technical.seed ?? "Not specified"}</dd></div><div><dt>Batch size</dt><dd>{configValue("batch_size")}</dd></div><div><dt>Maximum epochs</dt><dd>{configValue("max_epochs")}</dd></div></dl>
    </section>
    <section className="model-technical-section" aria-labelledby="preprocessing-configuration-heading"><h3 id="preprocessing-configuration-heading">Preprocessing configuration</h3>
      <div className="model-technical-preprocess-meta"><div><span>Weights enum</span><strong>{weightsEnum}</strong></div><div><span>Weight version</span><strong>{weightVersion}</strong></div></div>
      <div className="model-technical-normalization"><span>Normalization · mean (RGB)</span><div>{mean ? mean.map((value, index) => <article key={index}><span>{["Red", "Green", "Blue"][index]}</span><strong>{value.toFixed(3)}</strong></article>) : <p>Not specified</p>}</div></div>
      <div className="model-technical-normalization"><span>Normalization · standard deviation (RGB)</span><div>{deviation ? deviation.map((value, index) => <article key={index}><span>{["Red", "Green", "Blue"][index]}</span><strong>{value.toFixed(3)}</strong></article>) : <p>Not specified</p>}</div></div>
    </section>
    <section className="model-technical-section" aria-labelledby="model-artifact-heading"><h3 id="model-artifact-heading">Model artifact</h3>
      <article className="model-technical-artifact"><header><span className="model-technical-artifact-icon" aria-hidden="true">⬡</span><div><strong>Model artifact</strong><small>Trained model package</small></div><span className={`model-technical-status${technical.artifact_available ? " is-available" : ""}`}>{technical.artifact_available ? "Available" : "Unavailable"}</span></header><div><span>Retention date</span><strong>{retentionDate} UTC</strong></div></article>
    </section>
    <details className="model-technical-raw"><summary><span><strong>Raw configuration</strong><small>JSON · Preprocessing metadata</small></span><span aria-hidden="true">⌄</span></summary><pre className="app-code">{JSON.stringify(rawMetadata, null, 2)}</pre></details>
  </section>;
}

function TrainingSummaryPanel({ architecture, history, bestEpoch }: {
  architecture: string;
  history: ModelDetailData["history"];
  bestEpoch: number | null;
}) {
  const epochs = history.map((row) => row.epoch).filter((epoch) => Number.isFinite(epoch));
  const finalEpoch = epochs.length ? Math.max(...epochs) : null;
  const bestEpochPresent = bestEpoch !== null && epochs.includes(bestEpoch);
  const bestAtFinal = bestEpochPresent && finalEpoch === bestEpoch;
  return <section className="model-training-summary" aria-labelledby="model-training-summary-heading">
    <header className="model-training-heading"><span className="model-training-icon" aria-hidden="true">▣</span><div><h2 id="model-training-summary-heading">Training Summary</h2><p>{architecture} · Epoch overview</p></div></header>
    <div className="model-training-stats"><article><span aria-hidden="true">▱</span><small>Epochs recorded</small><strong>{epochs.length || "—"}</strong><p>Total recorded epochs</p></article><article><span aria-hidden="true">♜</span><small>Best epoch</small><strong>{bestEpoch ?? "—"}</strong><p>Best recorded performance</p></article></div>
    {epochs.length ? <section className="model-training-timeline" aria-labelledby="model-training-timeline-heading"><header><h3 id="model-training-timeline-heading">Training timeline</h3><span>{epochs.length} {epochs.length === 1 ? "epoch" : "epochs"}</span></header>
      <ol aria-label={`${architecture} recorded training epochs`}>{history.filter((row) => Number.isFinite(row.epoch)).map((row, index) => {
        const isBest = bestEpoch !== null && row.epoch === bestEpoch;
        return <li className={isBest ? "is-best" : ""} key={`${row.epoch}-${index}`} aria-label={`Epoch ${row.epoch}${isBest ? ", best epoch" : ", recorded epoch"}`}><span aria-hidden="true">{isBest ? "♜" : "✓"}</span><small>{row.epoch}</small></li>;
      })}</ol>
      <div className="model-training-legend"><span><i />Recorded epoch</span><span><i />Best epoch</span></div>
    </section> : <p className="model-training-empty">No training history was recorded for this architecture.</p>}
    <footer className="model-training-note"><strong>{bestAtFinal ? "Best performance at the final recorded epoch" : bestEpochPresent ? `Best recorded performance at epoch ${bestEpoch}` : "Best epoch is not available"}</strong><p>{bestEpochPresent ? `Epoch ${bestEpoch} is marked as the best recorded result.` : "No best epoch was recorded for this training run."}</p></footer>
  </section>;
}

function OverviewPanel({ architecture, model, testSize }: {
  architecture: string;
  model: ModelDetailData["model"];
  testSize: number;
}) {
  const accuracy = model.accuracy;
  const percent = (value: number | null) => value === null || !Number.isFinite(value) ? null : Math.max(0, Math.min(1, value)) * 100;
  const accuracyPercent = percent(accuracy);
  const score = model.score !== null && Number.isFinite(model.score) ? Math.max(0, Math.min(100, model.score)) : null;
  const correct = model.correct;
  const incorrect = model.incorrect;
  const testCount = Number.isFinite(testSize) && testSize > 0 ? testSize : null;
  const errorRate = incorrect !== null && testCount ? incorrect / testCount : null;
  const paramMillions = model.total_params === null || !Number.isFinite(model.total_params) ? null : model.total_params / 1_000_000;
  const metrics = [
    { title: "Macro average", entries: [{ label: "Precision", value: model.macro_precision }, { label: "Recall", value: model.macro_recall }, { label: "F1 Score", value: model.macro_f1 }] },
    { title: "Weighted average", entries: [{ label: "Precision", value: model.weighted_precision }, { label: "Recall", value: model.weighted_recall }, { label: "F1 Score", value: model.weighted_f1 }] },
  ];
  const formatAccuracy = accuracyPercent === null ? "—" : `${accuracyPercent.toFixed(1)}%`;

  return <section className="model-performance-card" aria-labelledby="model-performance-heading">
    <header className="model-performance-heading"><span className="model-performance-icon" aria-hidden="true">▦</span><div><h2 id="model-performance-heading">Model Performance</h2><p>Evaluation results · {architecture}</p></div></header>
    <section className="model-performance-hero" aria-label="Test accuracy summary">
      <div className="model-performance-score" style={{ background: `conic-gradient(var(--brand) ${score ?? 0}%, var(--surface-soft) ${score ?? 0}% 100%)` }} aria-label={`Overall score ${score === null ? "not recorded" : `${score.toFixed(0)} out of 100`}`}><div><strong>{score === null ? "—" : score.toFixed(0)}</strong><small>Overall score</small></div></div>
      <div className="model-performance-accuracy"><span>Test accuracy</span><strong>{formatAccuracy}</strong><p>{correct === null || !testCount ? "Correct predictions unavailable" : `${correct} out of ${testCount} predictions correct`}</p><div className="model-performance-progress" role="progressbar" aria-label="Test accuracy" aria-valuemin={0} aria-valuemax={100} aria-valuenow={accuracyPercent ?? 0} aria-valuetext={formatAccuracy}><i style={{ width: `${accuracyPercent ?? 0}%` }} /></div></div>
    </section>
    <div className="model-performance-predictions">
      <article><span className="model-performance-prediction-icon is-correct" aria-hidden="true">✓</span><div><small>Correct predictions</small><strong>{correct === null ? "—" : String(correct).padStart(2, "0")}</strong><p>{accuracyPercent === null ? "Accuracy not recorded" : `${accuracyPercent.toFixed(0)}% of test samples`}</p></div></article>
      <article><span className="model-performance-prediction-icon" aria-hidden="true">⊙</span><div><small>Incorrect predictions</small><strong>{incorrect === null ? "—" : String(incorrect).padStart(2, "0")}</strong><p>{errorRate === null ? "Error rate not recorded" : `${(errorRate * 100).toFixed(0)}% error rate`}</p></div></article>
    </div>
    <section className="model-performance-section" aria-labelledby="model-classification-heading"><h3 id="model-classification-heading"><span aria-hidden="true">▥</span> Classification metrics</h3>
      <div className="model-performance-metric-groups">{metrics.map((group) => <article className="model-performance-metric-card" key={group.title}><h4>{group.title}</h4>{group.entries.map((entry) => {
        const value = percent(entry.value);
        return <div className="model-performance-metric-row" key={entry.label}><span>{entry.label}</span><strong>{fmt(entry.value)}</strong><div className="model-performance-progress" role="progressbar" aria-label={`${group.title} ${entry.label}`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={value ?? 0} aria-valuetext={entry.value === null ? "Not recorded" : fmt(entry.value)}><i style={{ width: `${value ?? 0}%` }} /></div></div>;
      })}</article>)}</div>
    </section>
    <section className="model-performance-section" aria-labelledby="model-efficiency-heading"><h3 id="model-efficiency-heading"><span aria-hidden="true">ϟ</span> Speed &amp; efficiency</h3>
      <div className="model-performance-efficiency-grid">
        <article><span className="model-performance-efficiency-icon is-blue" aria-hidden="true">ϟ</span><small>Inference latency</small><strong>{model.latency_ms === null ? "Not measured" : <>{fmt(model.latency_ms, 2)} <small>ms</small></>}</strong></article>
        <article><span className="model-performance-efficiency-icon is-gold" aria-hidden="true">◴</span><small>Training duration</small><strong>{model.duration_seconds === null ? "Not recorded" : <>{fmt(model.duration_seconds, 2)} <small>s</small></>}</strong></article>
        <article><span className="model-performance-efficiency-icon" aria-hidden="true">⬡</span><small>Artifact size</small><strong>{model.artifact_size_bytes === null ? "Not recorded" : <>{(model.artifact_size_bytes / 1048576).toFixed(1)} <small>MB</small></>}</strong></article>
        <article><span className="model-performance-efficiency-icon is-green" aria-hidden="true">⌘</span><small>Model parameters</small><strong>{paramMillions === null ? "Not recorded" : <>{paramMillions.toFixed(2)} <small>M</small></>}</strong>{model.total_params === null ? null : <p>{model.total_params.toLocaleString()} parameters</p>}</article>
      </div>
      <div className="model-performance-end-to-end"><span><span aria-hidden="true">⌁</span> End-to-end latency</span><strong>{model.end_to_end_latency_ms === null ? "Not measured / reported" : `${fmt(model.end_to_end_latency_ms, 2)} ms`}</strong></div>
    </section>
    <footer className="model-performance-insight"><span aria-hidden="true">ⓘ</span><div><strong>Evaluation insight</strong><p>{testCount ? `Metrics use ${testCount} held-out test ${testCount === 1 ? "sample" : "samples"}. Results describe this split and may vary on new images.` : "The held-out test sample count is not available for this evaluation."}</p></div></footer>
  </section>;
}

export default function ModelDetailPanel({ data, architectureId = data.model.architecture }: { data: ModelDetailData; architectureId?: string }) {
  const [tab, setTab] = useState<Tab>("Overview");
  const [playgroundOpen, setPlaygroundOpen] = useState(false);
  const [selectedArchitecture, setSelectedArchitecture] = useState(data.model.architecture);
  const selectedArchitectureId = ARCHITECTURES.find((item) => item.api === selectedArchitecture)?.id ?? architectureId;
  const selectedModelQuery = useQuery({
    queryKey: ["model-detail", data.project.id, selectedArchitecture, data.run.id],
    enabled: selectedArchitecture !== data.model.architecture,
    queryFn: ({ signal }) => dashboardRequest<ModelDetailData>(
      `projects/${encodeURIComponent(data.project.id)}/models/${encodeURIComponent(selectedArchitectureId)}/${encodeURIComponent(data.run.id)}`,
      { signal },
    ),
    retry: 1,
  });
  const viewData = selectedArchitecture === data.model.architecture ? data : selectedModelQuery.data;
  const modelHistory = useMemo(() => {
    if (!viewData) return [];
    const matched = viewData.history.filter((row) => row.architecture === viewData.model.architecture);
    return matched.length || viewData.history.some((row) => row.architecture) ? matched : viewData.history;
  }, [viewData]);
  const tabId = (item: Tab) => `model-tab-${item.toLowerCase().replaceAll(/[^a-z0-9]+/g, "-")}`;
  const panelId = (item: Tab) => `${tabId(item)}-panel`;
  function moveTab(event: React.KeyboardEvent<HTMLButtonElement>, index: number) {
    const key = event.key;
    if (!["ArrowRight", "ArrowLeft", "Home", "End"].includes(key)) return;
    event.preventDefault();
    const next = key === "Home" ? 0 : key === "End" ? tabs.length - 1 : (index + (key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
    setTab(tabs[next]);
    document.getElementById(tabId(tabs[next]))?.focus();
  }
  const panel = (item: Tab, content: React.ReactNode) => tab === item ? <div id={panelId(item)} role="tabpanel" tabIndex={0} aria-labelledby={tabId(item)}>{content}</div> : null;
  const detailContent = !viewData
    ? selectedModelQuery.isError
      ? <div className="app-state" role="alert">Details for {selectedArchitecture} are unavailable. <button type="button" onClick={() => void selectedModelQuery.refetch()}>Retry</button></div>
      : <div className="app-state" role="status">Loading {selectedArchitecture} model details…</div>
    : <>
      {panel("Overview", <OverviewPanel architecture={viewData.model.architecture} model={viewData.model} testSize={viewData.run.test_size} />)}
      {panel("Training", <TrainingSummaryPanel architecture={viewData.model.architecture} history={modelHistory} bestEpoch={viewData.model.best_epoch} />)}
      {panel("Confusion", <ConfusionPanel architecture={viewData.model.architecture} accuracy={viewData.model.accuracy} confusion={viewData.confusion} />)}
      {panel("Class metrics", <ClassMetricsPanel architecture={viewData.model.architecture} model={viewData.model} classes={viewData.classes} />)}
      {panel("Dataset", <DatasetPanel architecture={viewData.model.architecture} dataset={viewData.dataset} />)}
      {panel("Technical", <TechnicalPanel architecture={viewData.model.architecture} technical={viewData.technical} />)}
    </>;
  return <section className="app-stack" aria-labelledby="model-detail-heading">
    <div className="app-page-head"><div><span className="eyebrow">Model dashboard</span><h1 id="model-detail-heading">{data.project.name}</h1><p className="app-muted">Architecture: {selectedArchitecture}{data.run.recommended_architecture === selectedArchitecture ? <span className="model-recommended-badge">Recommended</span> : null}</p></div><ExportPanel artifactAvailable={viewData?.technical.artifact_available ?? false} projectId={data.project.id} architecture={selectedArchitecture} runId={data.run.id} classMapping={viewData?.technical.class_map ?? {}} /></div>
    <ModelCharts architecture={data.model.architecture} activeArchitecture={selectedArchitecture} onArchitectureChange={setSelectedArchitecture} architectures={data.run.selected_architectures ?? []} recommendedArchitecture={data.run.recommended_architecture ?? null} runId={data.run.id} history={data.history} />
    {!playgroundOpen ? <button type="button" className="model-playground-cta" disabled={!viewData?.technical.artifact_available} onClick={() => setPlaygroundOpen(true)}>
      <span className="model-playground-cta-icon"><Sparkles size={22} aria-hidden="true" /></span>
      <span className="model-playground-cta-copy"><strong>Try your model in Playground</strong><small>{viewData?.technical.artifact_available ? "Upload an image and see this trained model’s prediction." : "Playground is available after a verified model artifact is ready."}</small></span>
      <span className="model-playground-cta-action">{viewData?.technical.artifact_available ? "Open Playground" : "Unavailable"}<ArrowRight size={18} aria-hidden="true" /></span>
    </button> : <div className="model-playground-view">
      <button type="button" className="app-button" onClick={() => setPlaygroundOpen(false)}><ArrowLeft size={16} aria-hidden="true" /> Back to model details</button>
      {viewData ? <PlaygroundPanel projectId={data.project.id} models={viewData.technical.artifact_available ? [{ id: `${selectedArchitectureId}:${data.run.id}`, name: viewData.model.architecture, architecture: selectedArchitectureId, runId: data.run.id }] : []} defaultModelId={`${selectedArchitectureId}:${data.run.id}`} /> : <div className="app-state" role={selectedModelQuery.isError ? "alert" : "status"}>{selectedModelQuery.isError ? "Model details are unavailable." : `Loading ${selectedArchitecture} model details…`}</div>}
    </div>}
    {!playgroundOpen ? <>
    <div className="app-tabs" role="tablist" aria-label="Model detail sections">{tabs.map((item, index) => <button id={tabId(item)} key={item} type="button" role="tab" aria-selected={tab === item} aria-controls={panelId(item)} tabIndex={tab === item ? 0 : -1} onClick={() => setTab(item)} onKeyDown={(event) => moveTab(event, index)}>{item}</button>)}</div>
    {detailContent}
    </> : null}
  </section>;
}
