"use client";

import { useState } from "react";
import { Illustration } from "@/components/illustration";
import { dashboardRequest } from "@/lib/dashboard/client-api";

type ExportFormat = "pytorch" | "onnx" | "tflite";

type ExportStatus = { id: string; format: string; status: "pending" | "processing" | "ready" | "failed" | "expired"; size_bytes: number | null; error_message?: string | null };

export default function ExportPanel({ artifactAvailable, retention, projectId, architecture, runId }: { artifactAvailable: boolean; retention: string | null; projectId: string; architecture: string; runId: string }) {
  const [format, setFormat] = useState<ExportFormat>("pytorch");
  const [message, setMessage] = useState<string | null>(null);
  const [reportMessage, setReportMessage] = useState<string | null>(null);
  const [reportLinks, setReportLinks] = useState<Record<string, string>>({});
  const [exportStatus, setExportStatus] = useState<ExportStatus | null>(null);
  const available = artifactAvailable;
  const exportPath = `projects/${encodeURIComponent(projectId)}/models/${encodeURIComponent(architecture)}/${encodeURIComponent(runId)}/exports`;
  const requestExport = async () => {
    if (!available) {
      setMessage("Export is unavailable until a verified model artifact is recorded.");
      return;
    }
    setMessage("Export queued."); setExportStatus({ id: "pending", format, status: "pending", size_bytes: null });
    try {
      const created = await dashboardRequest<ExportStatus>(`${exportPath}?format=${encodeURIComponent(format)}`, { method: "POST", body: {} });
      setExportStatus(created); setMessage(created.status === "ready" ? "Export is ready." : "Export is processing.");
      for (let attempt = 0; attempt < 20 && created.status !== "ready" && created.status !== "failed"; attempt += 1) {
        await new Promise((resolve) => setTimeout(resolve, 1500));
        const rows = await dashboardRequest<ExportStatus[]>(exportPath, {});
        const latest = rows.find((item) => item.id === created.id) ?? rows.find((item) => item.format === format);
        if (latest) { setExportStatus(latest); if (latest.status === "ready") setMessage("Export is ready."); if (latest.status === "failed") setMessage("Export failed. Retry when the worker is available."); if (latest.status === "ready" || latest.status === "failed") break; }
      }
    } catch { setExportStatus(null); setMessage("Export could not be queued. Try again when processing is available."); }
  };
  const downloadPath = `/dashboard/api/v1/${exportPath}/download?format=${encodeURIComponent(format)}`;
  const chartPath = (chart: string, chartFormat: "png" | "svg") =>
    `/dashboard/api/v1/projects/${encodeURIComponent(projectId)}/models/${encodeURIComponent(architecture)}/${encodeURIComponent(runId)}/charts/${chart}?format=${chartFormat}`;
  async function requestReport(kind: "comparison" | "dataset" | "evaluation") {
    setReportMessage("Generating report…");
    try {
      const report = await dashboardRequest<{ status: string }>(`projects/${encodeURIComponent(projectId)}/reports/${kind}?run_id=${encodeURIComponent(runId)}`, { method: "POST", body: {} });
      if (report.status === "ready") {
        setReportMessage(`${kind[0].toUpperCase()}${kind.slice(1)} report ready.`);
        setReportLinks((current) => ({ ...current, [kind]: `/dashboard/api/v1/projects/${encodeURIComponent(projectId)}/reports/${kind}/download?run_id=${encodeURIComponent(runId)}` }));
      } else setReportMessage("Report is unavailable.");
    } catch { setReportMessage("Report generation failed safely."); }
  }
  return <section className="app-panel" aria-labelledby="export-heading">
    <div className="app-page-head"><div><span className="eyebrow">Exports</span><h2 id="export-heading">Download a verified package</h2><p className="app-muted">Packages never include raw images, secrets, or private filesystem paths.</p></div></div>
    <div className="app-stack">
      <label className="app-field" htmlFor="export-format">Format<select id="export-format" value={format} onChange={(event) => setFormat(event.target.value as ExportFormat)}><option value="pytorch">PyTorch package</option><option value="onnx">ONNX package</option><option value="tflite">TFLite (conditional)</option></select></label>
      <p className="app-muted">Selected format: {format.toUpperCase()} · size and conversion status appear only after a real export job is recorded.</p>
      <button type="button" className="app-button app-button-primary" onClick={requestExport}>{available ? "Prepare export" : "Export unavailable"}</button>
      {message ? <p role="status" aria-live="polite">{message}{exportStatus?.status === "ready" ? <> · <a className="text-link" href={downloadPath}>Download package</a></> : null}</p> : null}
      {!available ? <Illustration className="state-illustration state-illustration-small" src="/illustrations/preparing-ai-model-download.svg" alt="" /> : null}<div className="app-grid app-grid-three"><article><h3>Model package</h3><p className="app-muted">Model, class mapping, preprocessing, metadata, inference code, requirements, licenses, and README.</p><p>Status: {available ? "Ready for secured export" : "Waiting for verified artifact"}</p></article><article><h3>Reports</h3><p className="app-muted">Comparison, dataset technical, and individual evaluation PDFs use canonical stored values.</p><div className="app-actions"><button type="button" className="app-button" disabled={!available} onClick={() => void requestReport("evaluation")}>Evaluation PDF</button><button type="button" className="app-button" disabled={!available} onClick={() => void requestReport("comparison")}>Comparison PDF</button></div>{reportMessage ? <p role="status">{reportMessage}</p> : null}{Object.entries(reportLinks).map(([kind, href]) => <a className="text-link" href={href} key={kind}>Download {kind} report</a>)}<h3>Charts</h3><p className="app-muted">Download measured training and comparison charts generated from persisted metrics.</p><div className="app-actions">{["comparison", "train_accuracy", "val_accuracy", "train_loss", "val_loss", "val_f1"].map((chart) => <span key={chart}><a className="text-link" href={chartPath(chart, "png")}>PNG {chart.replaceAll("_", " ")}</a>{" · "}<a className="text-link" href={chartPath(chart, "svg")}>SVG</a></span>)}</div></article><article><h3>Retention</h3><p className="app-muted">Artifacts expire after 30 days. Reports and metrics follow project retention.</p><p>{retention ? `Artifact expiry: ${retention}` : "Artifact expiry is not recorded."}</p></article></div>
    </div>
  </section>;
}
