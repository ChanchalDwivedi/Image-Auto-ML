"use client";

import { useMemo, useState } from "react";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis, CartesianGrid, Legend } from "recharts";
import type { ModelDetailData } from "./types";
import { PlaygroundPanel } from "@/components/dashboard/playground/playground-panel";
import ExportPanel from "@/components/dashboard/exports/export-panel";

const tabs = ["Overview", "Training", "Confusion", "Class metrics", "Dataset", "Technical", "Playground"] as const;
type Tab = typeof tabs[number];
const fmt = (value: number | null, digits = 3) => value === null || !Number.isFinite(value) ? "—" : value.toFixed(digits);
const metric = (label: string, value: string) => <div className="app-panel"><span className="panel-label">{label}</span><strong>{value}</strong></div>;

export default function ModelDetailPanel({ data }: { data: ModelDetailData }) {
  const [tab, setTab] = useState<Tab>("Overview");
  const strongest = useMemo(() => [...data.classes].filter((item) => item.f1 !== null).sort((a, b) => (b.f1 ?? -1) - (a.f1 ?? -1))[0], [data.classes]);
  const weakest = useMemo(() => [...data.classes].filter((item) => item.f1 !== null).sort((a, b) => (a.f1 ?? 2) - (b.f1 ?? 2))[0], [data.classes]);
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
  return <section className="app-stack" aria-labelledby="model-detail-heading">
    <div className="app-page-head"><div><span className="eyebrow">Model dashboard</span><h1 id="model-detail-heading">{data.model.architecture}</h1><p className="app-muted">Run {data.run.id} · {data.run.status} · dataset {data.run.dataset_id}</p></div></div>
    <div className="app-tabs" role="tablist" aria-label="Model detail sections">{tabs.map((item, index) => <button id={tabId(item)} key={item} type="button" role="tab" aria-selected={tab === item} aria-controls={panelId(item)} tabIndex={tab === item ? 0 : -1} onClick={() => setTab(item)} onKeyDown={(event) => moveTab(event, index)}>{item}</button>)}</div>
    {panel("Overview", <div className="app-stack"><div className="app-grid app-grid-four">{metric("Test accuracy", fmt(data.model.accuracy))}{metric("Macro F1", fmt(data.model.macro_f1))}{metric("Weighted F1", fmt(data.model.weighted_f1))}{metric("Overall score", fmt(data.model.score))}{metric("Correct", data.model.correct === null ? "—" : String(data.model.correct))}{metric("Incorrect", data.model.incorrect === null ? "—" : String(data.model.incorrect))}{metric("Latency", data.model.latency_ms === null ? "—" : `${fmt(data.model.latency_ms, 2)} ms`)}{metric("Artifact", data.model.artifact_size_bytes === null ? "—" : `${(data.model.artifact_size_bytes / 1048576).toFixed(1)} MB`)}</div><div className="app-panel"><h2>Recommendation</h2><p>{data.run.recommendation ?? "No recommendation was recorded."}</p></div><ExportPanel artifactAvailable={data.technical.artifact_available} retention={data.technical.retention} /></div>)}
    {panel("Training", <div className="app-stack"><div className="app-panel" style={{ height: 320 }}><h2>Training history</h2>{data.history.length ? <ResponsiveContainer width="100%" height="90%"><LineChart data={data.history}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="epoch" /><YAxis domain={[0, 1]} /><Tooltip /><Legend /><Line dataKey="train_accuracy" name="Train accuracy" stroke="#6366f1" /><Line dataKey="val_accuracy" name="Val accuracy" stroke="#22c55e" /><Line dataKey="val_f1" name="Val F1" stroke="#f59e0b" /></LineChart></ResponsiveContainer> : <p className="app-muted">No training history was recorded.</p>}</div><div className="app-panel"><h2>Checkpoint</h2><p>Best epoch: {data.model.best_epoch ?? "—"} · Early stopping is shown only when recorded.</p></div></div>)}
    {panel("Confusion", <div className="app-panel"><h2>Confusion matrix</h2>{data.confusion ? <div className="app-table-wrap"><table><caption>Rows are actual classes and columns are predicted classes.</caption><thead><tr><th scope="col">Actual / predicted</th>{data.confusion.labels.map((label) => <th scope="col" key={label}>{label}</th>)}</tr></thead><tbody>{data.confusion.labels.map((label, row) => <tr key={label}><th scope="row">{label}</th>{data.confusion!.labels.map((_, col) => <td key={col}>{data.confusion!.raw[row]?.[col] ?? 0} ({fmt((data.confusion!.normalized[row]?.[col] ?? 0) * 100, 1)}%)</td>)}</tr>)}</tbody></table></div> : <p className="app-muted">Confusion data is not available.</p>}</div>)}
    {panel("Class metrics", <div className="app-panel"><h2>Class metrics</h2>{data.classes.length ? <div className="app-table-wrap"><table><caption>Measured metrics on the held-out test split.</caption><thead><tr><th scope="col">Class</th><th scope="col">Support</th><th scope="col">Precision</th><th scope="col">Recall</th><th scope="col">F1</th></tr></thead><tbody>{data.classes.map((item) => <tr key={item.label}><th scope="row">{item.label}</th><td>{item.support}</td><td>{fmt(item.precision)}</td><td>{fmt(item.recall)}</td><td>{fmt(item.f1)}</td></tr>)}</tbody></table><p className="app-muted">Strongest measured F1: {strongest?.label ?? "—"}; weakest: {weakest?.label ?? "—"}.</p></div> : <p className="app-muted">No class metrics were recorded.</p>}</div>)}
    {panel("Dataset", <div className="app-panel"><h2>Dataset summary</h2>{data.dataset.expired ? <p role="status">Raw dataset content expired; retained aggregate statistics remain available.</p> : null}<dl>{Object.entries(data.dataset.counts).map(([key, value]) => <div key={key}><dt>{key}</dt><dd>{value ?? "—"}</dd></div>)}<div><dt>Splits</dt><dd>{Object.entries(data.dataset.splits).map(([key, value]) => `${key}: ${value ?? "—"}`).join(" · ") || "—"}</dd></div><div><dt>Dimensions</dt><dd>{data.dataset.dimensions ?? "—"}</dd></div><div><dt>Source / license</dt><dd>{data.dataset.source ?? "—"} / {data.dataset.license ?? "—"}</dd></div></dl></div>)}
    {panel("Technical", <div className="app-panel"><h2>Technical details</h2><dl><div><dt>Framework</dt><dd>{data.technical.framework ?? "—"}</dd></div><div><dt>Weights</dt><dd>{data.technical.weights ?? "—"}</dd></div><div><dt>Transfer learning</dt><dd>{data.technical.transfer_learning ?? "—"}</dd></div><div><dt>Seed</dt><dd>{data.technical.seed ?? "—"}</dd></div><div><dt>Artifact</dt><dd>{data.technical.artifact_available ? "Available" : "Unavailable"}</dd></div><div><dt>Retention</dt><dd>{data.technical.retention ?? "—"}</dd></div></dl><pre className="app-code">{JSON.stringify({ preprocess: data.technical.preprocess, class_map: data.technical.class_map, config: data.technical.config, hardware: data.technical.hardware, versions: data.technical.versions }, null, 2)}</pre></div>)}
    {panel("Playground", <PlaygroundPanel projectId={data.project.id} models={data.technical.artifact_available ? [{ id: `${data.model.architecture}:${data.run.id}`, name: data.model.architecture, architecture: data.model.architecture, runId: data.run.id }] : []} defaultModelId={`${data.model.architecture}:${data.run.id}`} />)}
  </section>;
}
