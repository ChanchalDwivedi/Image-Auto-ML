"use client";

import { useEffect, useRef, useState } from "react";
import { DashboardApiError, dashboardRequest } from "@/lib/dashboard/client-api";

type ExportFormat = "pytorch" | "onnx" | "tflite";
type ExportStatus = {
  id: string;
  format: string;
  status: "pending" | "processing" | "ready" | "failed" | "expired";
  size_bytes: number | null;
};

export default function ExportPanel({ artifactAvailable, projectId, architecture, runId, classMapping }: {
  artifactAvailable: boolean;
  projectId: string;
  architecture: string;
  runId: string;
  classMapping: Record<string, number>;
}) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [format, setFormat] = useState<ExportFormat>("pytorch");
  const [message, setMessage] = useState<string | null>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const dialogRef = useRef<HTMLDivElement>(null);
  const exportPath = `projects/${encodeURIComponent(projectId)}/models/${encodeURIComponent(architecture)}/${encodeURIComponent(runId)}/exports`;
  const canExport = artifactAvailable && Object.keys(classMapping).length >= 2;
  const safeArchitecture = architecture.toLowerCase().replaceAll(/[^a-z0-9]+/g, "-").replaceAll(/^-|-$/g, "");
  const downloadPath = `/dashboard/api/v1/${exportPath}/download?format=${format}`;

  useEffect(() => {
    if (!open) return;
    closeRef.current?.focus();
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !busy) {
        setOpen(false);
        window.setTimeout(() => triggerRef.current?.focus(), 0);
      }
      if (event.key !== "Tab" || !dialogRef.current) return;
      const focusable = [...dialogRef.current.querySelectorAll<HTMLElement>("button:not(:disabled), input:not(:disabled), a[href]")];
      if (!focusable.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open, busy]);

  function closeDialog() {
    if (busy) return;
    setOpen(false);
    window.setTimeout(() => triggerRef.current?.focus(), 0);
  }

  async function downloadExport() {
    if (!canExport || busy) return;
    setBusy(true);
    setMessage("Preparing your ZIP file…");
    try {
      const created = await dashboardRequest<ExportStatus>(`${exportPath}?format=${format}`, { method: "POST", body: {} });
      let latest = created;
      for (let attempt = 0; attempt < 80 && latest.status !== "ready" && latest.status !== "failed"; attempt += 1) {
        await new Promise((resolve) => window.setTimeout(resolve, 1500));
        const rows = await dashboardRequest<ExportStatus[]>(exportPath);
        latest = rows.find((item) => item.id === created.id) ?? latest;
      }
      if (latest.status !== "ready") {
        setMessage(latest.status === "failed"
          ? "The selected model file could not be packaged. Check that the worker is running and that this format is available."
          : "The ZIP is still being prepared. Click Download ZIP to check again.");
        return;
      }
      setMessage("Your ZIP is ready. Download starting…");
      const link = document.createElement("a");
      link.href = downloadPath;
      link.download = `${safeArchitecture}-model-${format}.zip`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => {
        setOpen(false);
        triggerRef.current?.focus();
      }, 300);
    } catch (error) {
      if (error instanceof DashboardApiError && error.status === 503) {
        setMessage("The export worker is unavailable. Start the worker, then try again.");
      } else {
        setMessage("The ZIP could not be prepared. Try again in a moment.");
      }
    } finally {
      setBusy(false);
    }
  }

  return <>
    <button ref={triggerRef} type="button" className="app-button app-button-primary model-export-trigger" onClick={() => { setMessage(null); setFormat("pytorch"); setOpen(true); }}>Export Model</button>
    {open ? <div className="app-dialog-backdrop model-export-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) closeDialog(); }}>
      <div ref={dialogRef} className="model-export-dialog" role="dialog" aria-modal="true" aria-labelledby="model-export-title" aria-describedby="model-export-description">
        <header className="model-export-dialog-header"><div><h2 id="model-export-title">Export Model</h2><p id="model-export-description">Choose the model file for your {architecture} ZIP.</p></div><button ref={closeRef} type="button" className="model-export-close" aria-label="Close export dialog" onClick={closeDialog} disabled={busy}>×</button></header>
        <fieldset className="model-export-options" disabled={busy || !canExport}>
          <legend>Model extension</legend>
          <label><input type="radio" name="model-export-format" value="pytorch" checked={format === "pytorch"} onChange={() => { setFormat("pytorch"); setMessage(null); }} /><span><strong>.pth</strong><small>PyTorch</small></span></label>
          <label><input type="radio" name="model-export-format" value="onnx" checked={format === "onnx"} onChange={() => { setFormat("onnx"); setMessage(null); }} /><span><strong>.onnx</strong><small>ONNX</small></span></label>
          <label><input type="radio" name="model-export-format" value="tflite" checked={format === "tflite"} onChange={() => { setFormat("tflite"); setMessage(null); }} /><span><strong>.tflite</strong><small>LiteRT</small></span></label>
        </fieldset>
        {!canExport ? <p className="model-export-status" role="status">A verified model and class mapping are required for export.</p> : null}
        {message ? <p className="model-export-status" role="status" aria-live="polite">{message}</p> : null}
        <footer className="model-export-actions"><button type="button" className="app-button" onClick={closeDialog} disabled={busy}>Close</button><button type="button" className="app-button app-button-primary" onClick={() => void downloadExport()} disabled={!canExport || busy}>{busy ? "Preparing ZIP…" : "Download ZIP"}<span aria-hidden="true"> ↓</span></button></footer>
      </div>
    </div> : null}
  </>;
}
