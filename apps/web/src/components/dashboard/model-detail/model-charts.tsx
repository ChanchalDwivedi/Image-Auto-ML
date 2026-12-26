"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis, CartesianGrid } from "recharts";
import { MoreHorizontal } from "lucide-react";
import type { ModelDetailData } from "./types";
import { architecturesForGraphTabs, historyForGraphTab } from "./model-chart-data";

type History = ModelDetailData["history"];

const charts = [
  { key: "train_accuracy", title: "Training accuracy", color: "#4f46e5", percent: true },
  { key: "val_accuracy", title: "Validation accuracy", color: "#0f9c8f", percent: true },
  { key: "train_loss", title: "Training loss", color: "#d97706", percent: false },
  { key: "val_loss", title: "Validation loss", color: "#db4d69", percent: false },
  { key: "val_f1", title: "Validation macro F1", color: "#7c3aed", percent: true },
] as const;

function resolveSvgStyles(source: SVGSVGElement, clone: SVGSVGElement) {
  const sourceNodes = [source, ...source.querySelectorAll<SVGElement>("*")];
  const cloneNodes = [clone, ...clone.querySelectorAll<SVGElement>("*")];
  const properties = ["fill", "stroke", "stroke-width", "stroke-dasharray", "font-family", "font-size", "font-weight", "opacity", "text-anchor"];
  sourceNodes.forEach((node, index) => {
    const target = cloneNodes[index];
    if (!target) return;
    const style = getComputedStyle(node);
    for (const property of properties) {
      const value = style.getPropertyValue(property);
      if (value) target.style.setProperty(property, value);
    }
  });
}

function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

async function canvasForChart(svg: SVGSVGElement): Promise<HTMLCanvasElement> {
  const clone = svg.cloneNode(true) as SVGSVGElement;
  const rect = svg.getBoundingClientRect();
  const width = Math.max(1, Math.round(rect.width * 2));
  const height = Math.max(1, Math.round(rect.height * 2));
  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  clone.setAttribute("width", String(width));
  clone.setAttribute("height", String(height));
  clone.setAttribute("viewBox", `0 0 ${rect.width} ${rect.height}`);
  resolveSvgStyles(svg, clone);
  const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(clone)], { type: "image/svg+xml;charset=utf-8" }));
  try {
    const image = new Image();
    image.src = url;
    await image.decode();
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext("2d");
    if (!context) throw new Error("Canvas is unavailable");
    context.fillStyle = "#ffffff";
    context.fillRect(0, 0, width, height);
    context.drawImage(image, 0, 0, width, height);
    return canvas;
  } finally {
    URL.revokeObjectURL(url);
  }
}

async function pdfFromCanvas(canvas: HTMLCanvasElement): Promise<Blob> {
  const jpeg = await new Promise<Blob>((resolve, reject) => canvas.toBlob((blob) => blob ? resolve(blob) : reject(new Error("Chart image encoding failed")), "image/jpeg", 0.96));
  const imageBytes = new Uint8Array(await jpeg.arrayBuffer());
  const encoder = new TextEncoder();
  const chunks: Uint8Array[] = [];
  const offsets = [0];
  let length = 0;
  const add = (chunk: Uint8Array | string) => {
    const bytes = typeof chunk === "string" ? encoder.encode(chunk) : chunk;
    chunks.push(bytes);
    length += bytes.length;
  };
  add("%PDF-1.4\n");
  const object = (id: number, body: string) => {
    offsets[id] = length;
    add(`${id} 0 obj\n${body}\nendobj\n`);
  };
  object(1, "<< /Type /Catalog /Pages 2 0 R >>");
  object(2, "<< /Type /Pages /Kids [3 0 R] /Count 1 >>");
  object(3, "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 792 612] /Resources << /XObject << /Chart 4 0 R >> >> /Contents 5 0 R >>");
  offsets[4] = length;
  add(`4 0 obj\n<< /Type /XObject /Subtype /Image /Width ${canvas.width} /Height ${canvas.height} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${imageBytes.length} >>\nstream\n`);
  add(imageBytes);
  add("\nendstream\nendobj\n");
  const scale = Math.min(720 / canvas.width, 540 / canvas.height);
  const width = canvas.width * scale;
  const height = canvas.height * scale;
  const content = `q\n${width} 0 0 ${height} ${(792 - width) / 2} ${(612 - height) / 2} cm\n/Chart Do\nQ\n`;
  object(5, `<< /Length ${encoder.encode(content).length} >>\nstream\n${content}endstream`);
  const xref = length;
  add(`xref\n0 6\n0000000000 65535 f \n${offsets.slice(1).map((offset) => `${String(offset).padStart(10, "0")} 00000 n \n`).join("")}trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF`);
  const blobParts: BlobPart[] = chunks.map((chunk) => {
    const copy = new Uint8Array(chunk.byteLength);
    copy.set(chunk);
    return copy.buffer;
  });
  return new Blob(blobParts, { type: "application/pdf" });
}

async function downloadChart(svg: SVGSVGElement, format: "png" | "svg" | "pdf", filename: string) {
  if (format === "svg") {
    const clone = svg.cloneNode(true) as SVGSVGElement;
    const rect = svg.getBoundingClientRect();
    clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
    clone.setAttribute("width", String(Math.round(rect.width)));
    clone.setAttribute("height", String(Math.round(rect.height)));
    clone.setAttribute("viewBox", `0 0 ${rect.width} ${rect.height}`);
    resolveSvgStyles(svg, clone);
    saveBlob(new Blob([new XMLSerializer().serializeToString(clone)], { type: "image/svg+xml;charset=utf-8" }), `${filename}.svg`);
    return;
  }
  const canvas = await canvasForChart(svg);
  if (format === "pdf") {
    saveBlob(await pdfFromCanvas(canvas), `${filename}.pdf`);
    return;
  }
  const blob = await new Promise<Blob>((resolve, reject) => canvas.toBlob((image) => image ? resolve(image) : reject(new Error("Chart image encoding failed")), "image/png"));
  saveBlob(blob, `${filename}.png`);
}

export function ModelCharts({ architecture, activeArchitecture, onArchitectureChange, architectures, recommendedArchitecture, runId, history }: {
  architecture: string;
  activeArchitecture: string;
  onArchitectureChange: (architecture: string) => void;
  architectures: string[];
  recommendedArchitecture: string | null;
  runId: string;
  history: History;
}) {
  const chartRegion = useRef<HTMLElement>(null);
  const architectureTabs = useMemo(() => architecturesForGraphTabs(architectures, history), [architectures, history]);
  const [requestedArchitecture, setSelectedArchitecture] = useState(architecture);
  const selectedArchitecture = architectureTabs.includes(activeArchitecture)
    ? activeArchitecture
    : architectureTabs.includes(requestedArchitecture)
      ? requestedArchitecture
    : architectureTabs[0] ?? architecture;
  const selectedHistory = useMemo(() => historyForGraphTab(history, selectedArchitecture), [history, selectedArchitecture]);
  const hasAnyData = charts.some(({ key }) => selectedHistory.some((row) => typeof row[key] === "number" && Number.isFinite(row[key])));
  const tabSlug = (item: string) => item.toLowerCase().replace(/[^a-z0-9]+/g, "-");
  const panelId = `model-graph-panel-${tabSlug(selectedArchitecture)}`;

  useEffect(() => {
    const closeOnOutsideClick = (event: PointerEvent) => {
      if (event.target instanceof Node && !chartRegion.current?.contains(event.target)) {
        chartRegion.current?.querySelectorAll<HTMLDetailsElement>("details[open]").forEach((menu) => menu.removeAttribute("open"));
      }
    };
    document.addEventListener("pointerdown", closeOnOutsideClick);
    return () => document.removeEventListener("pointerdown", closeOnOutsideClick);
  }, []);

  return <section className="model-charts-section" aria-labelledby="model-charts-heading" ref={chartRegion}>
    <div className="model-charts-heading">
      <div><h2 id="model-charts-heading">Model performance</h2></div>
    </div>
    {architectureTabs.length > 1 ? <><p className="app-muted model-graph-tab-help">Choose an architecture to view its metrics and graphs.</p><div className="model-graph-tabs" role="tablist" aria-label="Select architecture for model details and graphs">
      {architectureTabs.map((item) => <button key={item} id={`model-graph-tab-${tabSlug(item)}`} type="button" role="tab"
        aria-selected={selectedArchitecture === item} aria-controls={`model-graph-panel-${tabSlug(item)}`}
        tabIndex={0} onClick={() => { setSelectedArchitecture(item); onArchitectureChange(item); }} onKeyDown={(event) => {
          if (!["ArrowRight", "ArrowLeft", "Home", "End"].includes(event.key)) return;
          event.preventDefault();
          const current = architectureTabs.indexOf(item);
          const next = event.key === "Home" ? 0 : event.key === "End" ? architectureTabs.length - 1
            : (current + (event.key === "ArrowRight" ? 1 : -1) + architectureTabs.length) % architectureTabs.length;
          const nextArchitecture = architectureTabs[next];
          setSelectedArchitecture(nextArchitecture);
          onArchitectureChange(nextArchitecture);
          document.getElementById(`model-graph-tab-${tabSlug(nextArchitecture)}`)?.focus();
        }}>
        {item}{item === recommendedArchitecture ? <span className="model-recommended-badge">Recommended</span> : null}
      </button>)}
    </div></> : null}
    <div id={panelId} role="tabpanel" aria-label={`${selectedArchitecture} training graphs`}
      aria-labelledby={architectureTabs.length > 1 ? `model-graph-tab-${tabSlug(selectedArchitecture)}` : "model-charts-heading"}>
    {hasAnyData ? <div className="model-charts-grid">
      {charts.map(({ key, title, color, percent }) => {
        const available = selectedHistory.some((row) => typeof row[key] === "number" && Number.isFinite(row[key]));
        return <article className="model-chart-card" key={`${selectedArchitecture}-${key}`}>
          <header className="model-chart-card-head">
            <h3>{title}</h3>
            {available ? <details className="model-chart-menu">
              <summary aria-label={`Download ${title} chart`} title={`Download ${title} chart`}>
                <MoreHorizontal size={20} aria-hidden="true" />
              </summary>
              <div className="model-chart-menu-list" role="group" aria-label={`${title} download formats`}>
                {(["png", "svg", "pdf"] as const).map((format) => <button
                  key={format}
                  type="button"
                  onClick={(event) => {
                    const svg = event.currentTarget.closest("article")?.querySelector<SVGSVGElement>(".recharts-wrapper svg");
                    event.currentTarget.closest("details")?.removeAttribute("open");
                    if (!svg) return;
                    const safeName = `${selectedArchitecture}-${runId}-${key}`.replace(/[^a-zA-Z0-9_-]+/g, "-");
                    void downloadChart(svg, format, safeName);
                  }}
                >Download {format.toUpperCase()}</button>)}
              </div>
            </details> : null}
          </header>
          {available ? <div className="model-chart-plot">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={selectedHistory} margin={{ top: 10, right: 12, left: 0, bottom: 4 }}>
                <CartesianGrid stroke="var(--border)" strokeDasharray="4 4" vertical={false} />
                <XAxis dataKey="epoch" tickLine={false} axisLine={false} tick={{ fill: "var(--muted)", fontSize: 11 }} />
                <YAxis domain={percent ? [0, 1] : ["auto", "auto"]} tickLine={false} axisLine={false}
                  tick={{ fill: "var(--muted)", fontSize: 11 }} width={42}
                  tickFormatter={(value: number) => percent ? `${Math.round(value * 100)}%` : Number(value).toPrecision(2)} />
                <Tooltip formatter={(value) => typeof value === "number" ? (percent ? `${(value * 100).toFixed(2)}%` : value.toFixed(5)) : "Not available"}
                  labelFormatter={(epoch) => `Epoch ${epoch}`} />
                <Line type="monotone" dataKey={key} name={title} stroke={color} strokeWidth={2.5}
                  dot={{ r: 2.5, fill: color, strokeWidth: 0 }} activeDot={{ r: 5 }} connectNulls={false} />
              </LineChart>
            </ResponsiveContainer>
          </div> : <p className="model-chart-empty">{key === "val_f1"
            ? `Per-epoch validation macro F1 was not recorded for ${selectedArchitecture}. The Macro F1 in Overview is measured separately on the held-out test split.`
            : "No persisted values for this metric."}</p>}
        </article>;
      })}
    </div> : <div className="app-panel"><p className="app-muted">No training history was recorded for this model.</p></div>}
    </div>
  </section>;
}
