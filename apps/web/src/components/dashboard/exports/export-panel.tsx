"use client";

import { useEffect, useRef, useState } from "react";
import { dashboardRequest } from "@/lib/dashboard/client-api";

type ExportStatus = {
  id: string;
  format: string;
  status: "pending" | "processing" | "ready" | "failed" | "expired";
  size_bytes: number | null;
  expires_at?: string | null;
};

const PACKAGE_FILES = [
  [".pth", "PyTorch model weights"],
  [".onnx", "ONNX model"],
  [".json", "Class mapping, preprocessing, and model metadata"],
  [".py", "Inference helper"],
  [".txt", "Requirements and licenses"],
  [".md", "README and usage instructions"],
] as const;

export default function ExportPanel({ artifactAvailable, projectId, architecture, runId, classMapping }: {
  artifactAvailable: boolean;
  projectId: string;
  architecture: string;
  runId: string;
  classMapping: Record<string, number>;
}) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [checking, setChecking] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [exportStatus, setExportStatus] = useState<ExportStatus | null>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const dialogRef = useRef<HTMLDivElement>(null);
  const exportPath = `projects/${encodeURIComponent(projectId)}/models/${encodeURIComponent(architecture)}/${encodeURIComponent(runId)}/exports`;
  const classes = Object.entries(classMapping).sort((left, right) => left[1] - right[1]);
  const canExport = artifactAvailable && classes.length >= 2;
  const safeArchitecture = architecture.toLowerCase().replaceAll(/[^a-z0-9]+/g, "-").replaceAll(/^-|-$/g, "");
  const downloadPath = `/dashboard/api/v1/${exportPath}/download?format=zip`;

  useEffect(() => {
    if (!open) return;
    closeRef.current?.focus();
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
      if (event.key !== "Tab" || !dialogRef.current) return;
      const focusable = [...dialogRef.current.querySelectorAll<HTMLElement>("button:not(:disabled), a[href]")];
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open, busy]);

  useEffect(() => {
    if (!open || !canExport) return;
    let cancelled = false;
    void dashboardRequest<ExportStatus[]>(exportPath).then((rows) => {
      if (cancelled) return;
      const latest = rows.find((item) => item.format === "zip");
      setExportStatus(latest ?? null);
      if (latest?.status === "ready") setMessage("Your complete model package is ready to download.");
      else if (latest?.status === "pending" || latest?.status === "processing") setMessage("Your model package is still being prepared.");
      else if (latest?.status === "failed") setMessage("The previous export failed. You can retry the package export.");
      else setMessage(null);
    }).catch(() => {
      if (!cancelled) setMessage("Could not check for an existing export. You can still start a new export.");
    }).finally(() => {
      if (!cancelled) setChecking(false);
    });
    return () => { cancelled = true; };
  }, [open, canExport, exportPath]);

  function closeDialog() {
    setOpen(false);
    window.setTimeout(() => triggerRef.current?.focus(), 0);
  }

  async function refreshStatus() {
    setChecking(true);
    try {
      const rows = await dashboardRequest<ExportStatus[]>(exportPath);
      const latest = rows.find((item) => item.format === "zip") ?? null;
      setExportStatus(latest);
      setMessage(latest?.status === "ready" ? "Your complete model package is ready to download."
        : latest?.status === "failed" ? "The export failed. Retry the package export."
          : latest ? "Your model package is still being prepared." : "No export has been created yet.");
    } catch {
      setMessage("Could not check the export status. Try again shortly.");
    } finally {
      setChecking(false);
    }
  }

  async function requestExport() {
    if (!canExport || busy) return;
    setBusy(true);
    setMessage("Preparing your complete model package…");
    setExportStatus({ id: "pending", format: "zip", status: "pending", size_bytes: null });
    try {
      const created = await dashboardRequest<ExportStatus>(`${exportPath}?format=zip`, { method: "POST", body: {} });
      setExportStatus(created);
      let latest = created;
      for (let attempt = 0; attempt < 20 && latest.status !== "ready" && latest.status !== "failed"; attempt += 1) {
        await new Promise((resolve) => window.setTimeout(resolve, 1500));
        const rows = await dashboardRequest<ExportStatus[]>(exportPath);
        latest = rows.find((item) => item.id === created.id) ?? rows.find((item) => item.format === "zip") ?? latest;
        setExportStatus(latest);
      }
      setMessage(latest.status === "ready" ? "Your complete model package is ready to download."
        : latest.status === "failed" ? "The export failed. You can retry the package export."
          : "Export is still processing. Check status again in a moment.");
    } catch {
      setExportStatus(null);
      setMessage("Export could not be started. Check that the worker is available and try again.");
    } finally {
      setBusy(false);
    }
  }

  return <>
    <button ref={triggerRef} type="button" className="app-button app-button-primary model-export-trigger" onClick={() => setOpen(true)}>Export Model</button>
    {open ? <div className="app-dialog-backdrop model-export-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) closeDialog(); }}>
      <div ref={dialogRef} className="model-export-dialog" role="dialog" aria-modal="true" aria-labelledby="model-export-title" aria-describedby="model-export-description">
        <header className="model-export-dialog-header"><div className="model-export-title-mark" aria-hidden="true">↓</div><div><h2 id="model-export-title">Export Model</h2><p id="model-export-description">Download the trained {architecture} model with class names and every supported model file.</p></div><button ref={closeRef} type="button" className="model-export-close" aria-label="Close export dialog" onClick={closeDialog}>×</button></header>
        <ol className="model-export-steps" aria-label="Export steps"><li className="is-complete"><span>1</span><strong>Configure</strong></li><li className={exportStatus ? "is-current" : ""}><span>2</span><strong>Package</strong></li><li className={exportStatus?.status === "ready" ? "is-current" : ""}><span>3</span><strong>Download</strong></li></ol>
        <section className="model-export-section"><header><div><h3>Complete model package</h3><p>{architecture} · Includes model weights, class names, and inference metadata</p></div><span className="model-export-format">.ZIP</span></header>
          <div className="model-export-file-grid">{PACKAGE_FILES.map(([extension, label]) => <article key={extension}><strong>{extension}</strong><span>{label}</span></article>)}</div>
        </section>
        <section className="model-export-section model-export-classes"><header><div><h3>Classes included</h3><p>These exact class names are written to class_mapping.json.</p></div><span>{classes.length} classes</span></header>
          {classes.length ? <ul>{classes.map(([name, index]) => <li key={name}><span aria-hidden="true">✓</span><strong>{name}</strong><small>Class {index + 1}</small></li>)}</ul> : <p className="app-muted">Class names are unavailable for this model.</p>}
        </section>
        {!canExport ? <p className="model-export-unavailable" role="status">A verified model artifact and class mapping are required before export is available.</p> : null}
        {message ? <p className="model-export-status" role="status" aria-live="polite">{message}{exportStatus?.size_bytes ? ` · ${(exportStatus.size_bytes / 1048576).toFixed(1)} MB` : ""}</p> : null}
        <footer className="model-export-actions"><button type="button" className="app-button" onClick={closeDialog}>Close</button>{exportStatus?.status === "ready" ? <a className="app-button app-button-primary" href={downloadPath} download={`${safeArchitecture}-model-package.zip`}>Download model package <span aria-hidden="true">↓</span></a> : <><button type="button" className="app-button" onClick={() => void refreshStatus()} disabled={!canExport || checking || busy}>{checking ? "Checking…" : "Check status"}</button><button type="button" className="app-button app-button-primary" onClick={() => void requestExport()} disabled={!canExport || checking || busy}>{busy ? "Preparing…" : "Start export"}<span aria-hidden="true"> →</span></button></>}</footer>
      </div>
    </div> : null}
  </>;
}
