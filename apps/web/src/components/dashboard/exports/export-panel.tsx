"use client";

import { useState } from "react";
import { Illustration } from "@/components/illustration";

type ExportFormat = "pytorch" | "onnx" | "tflite";

export default function ExportPanel({ artifactAvailable, retention }: { artifactAvailable: boolean; retention: string | null }) {
  const [format, setFormat] = useState<ExportFormat>("pytorch");
  const [message, setMessage] = useState<string | null>(null);
  const available = artifactAvailable;
  const requestExport = () => {
    if (!available) {
      setMessage("Export is unavailable until a verified model artifact is recorded.");
      return;
    }
    setMessage("Export requests will appear here when the secured artifact service is configured.");
  };
  return <section className="app-panel" aria-labelledby="export-heading">
    <div className="app-page-head"><div><span className="eyebrow">Exports</span><h2 id="export-heading">Download a verified package</h2><p className="app-muted">Packages never include raw images, secrets, or private filesystem paths.</p></div></div>
    <div className="app-stack">
      <label className="app-field" htmlFor="export-format">Format<select id="export-format" value={format} onChange={(event) => setFormat(event.target.value as ExportFormat)}><option value="pytorch">PyTorch package</option><option value="onnx">ONNX package</option><option value="tflite">TFLite (conditional)</option></select></label>
      <p className="app-muted">Selected format: {format.toUpperCase()} · size and conversion status appear only after a real export job is recorded.</p>
      <button type="button" className="app-button app-button-primary" onClick={requestExport}>{available ? "Prepare export" : "Export unavailable"}</button>
      {message ? <p role="status" aria-live="polite">{message}</p> : null}
      {!available ? <Illustration className="state-illustration state-illustration-small" src="/illustrations/preparing-ai-model-download.svg" alt="" /> : null}<div className="app-grid app-grid-three"><article><h3>Model package</h3><p className="app-muted">Model, class mapping, preprocessing, metadata, inference code, requirements, licenses, and README.</p><p>Status: {available ? "Ready for secured export" : "Waiting for verified artifact"}</p></article><article><h3>Reports</h3><p className="app-muted">Comparison, dataset technical, and individual evaluation PDFs use canonical stored values.</p><p>Status: {available ? "Available when report job is configured" : "Waiting for evaluation data"}</p></article><article><h3>Retention</h3><p className="app-muted">Artifacts expire after 30 days. Reports and metrics follow project retention.</p><p>{retention ? `Artifact expiry: ${retention}` : "Artifact expiry is not recorded."}</p></article></div>
    </div>
  </section>;
}
