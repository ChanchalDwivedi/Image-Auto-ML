"use client";

import { ChangeEvent, DragEvent, useRef, useState } from "react";
import { Illustration } from "@/components/illustration";

type ModelOption = { id: string; name: string; architecture: string; runId?: string };
type Prediction = { label: string; probability: number };
type PlaygroundPanelProps = {
  models: ModelOption[];
  defaultModelId?: string;
  projectId?: string;
  inferencePath?: string;
};

const MAX_BYTES = 10 * 1024 * 1024;
const ACCEPTED = ["image/jpeg", "image/png"];

export function PlaygroundPanel({ models, defaultModelId, projectId, inferencePath }: PlaygroundPanelProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [modelId, setModelId] = useState(defaultModelId ?? models[0]?.id ?? "");
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [predictions, setPredictions] = useState<Prediction[]>([]);
  const [predictionWarning, setPredictionWarning] = useState<string | null>(null);
  const [predictionId, setPredictionId] = useState<string | null>(null);
  const [latencyMs, setLatencyMs] = useState<number | null>(null);
  const [feedback, setFeedback] = useState<"correct" | "incorrect" | null>(null);
  const [feedbackStatus, setFeedbackStatus] = useState<string | null>(null);
  const [status, setStatus] = useState<"idle" | "running" | "error">("idle");
  const [error, setError] = useState<string | null>(null);

  const canRun = Boolean(file && modelId && (projectId || inferencePath));

  function choose(next: File | undefined) {
    setError(null);
    setPredictions([]);
    setPredictionWarning(null);
    setPredictionId(null);
    setLatencyMs(null);
    setFeedback(null);
    setFeedbackStatus(null);
    if (!next) return;
    if (!ACCEPTED.includes(next.type)) return setError("Choose a JPEG or PNG image.");
    if (next.size > MAX_BYTES) return setError("Images must be 10 MB or smaller.");
    if (preview) URL.revokeObjectURL(preview);
    setFile(next);
    setPreview(URL.createObjectURL(next));
  }

  function onFileChange(event: ChangeEvent<HTMLInputElement>) { choose(event.target.files?.[0]); }
  function onDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    choose(event.dataTransfer.files?.[0]);
  }

  async function run() {
    if (!canRun || status === "running") return;
    const selectedFile = file;
    if (!selectedFile) return;
    setStatus("running"); setError(null); setPredictions([]); setPredictionWarning(null); setPredictionId(null); setFeedback(null); setFeedbackStatus(null);
    window.dispatchEvent(new CustomEvent("viora:event", { detail: { name: "Prediction started", priority: 4, durationMs: 0 } }));
    const started = performance.now();
    try {
      const [architecture, runId] = modelId.split(":");
      if (!architecture || !runId || !projectId) throw new Error("A valid model selection is required.");
      const response = await fetch(inferencePath ?? `/dashboard/api/v1/projects/${encodeURIComponent(projectId)}/models/${encodeURIComponent(architecture)}/${encodeURIComponent(runId)}/predict`, { method: "POST", body: selectedFile, headers: { "Content-Type": selectedFile.type }, credentials: "same-origin" });
      if (!response.ok) throw new Error("Prediction was unavailable. Try again.");
      const payload = await response.json() as { predicted_class?: string; scores?: Record<string, number>; low_confidence?: boolean; warning?: string | null };
      if (typeof payload.predicted_class !== "string" || !payload.scores || typeof (payload as { id?: string }).id !== "string") throw new Error("The response did not contain predictions.");
      setPredictionId((payload as { id: string }).id);
      setPredictionWarning(payload.low_confidence && payload.warning ? payload.warning : null);
      setPredictions(Object.entries(payload.scores).map(([label, probability]) => ({ label, probability })).filter((item) => Number.isFinite(item.probability)));
      window.dispatchEvent(new CustomEvent("viora:event", { detail: { name: "Prediction complete", priority: 4, durationMs: 4200 } }));
      setLatencyMs(Math.round(performance.now() - started)); setStatus("idle");
    } catch (cause) { window.dispatchEvent(new CustomEvent("viora:event", { detail: { name: "Error", priority: 5, durationMs: 3200 } })); setStatus("error"); setError(cause instanceof Error ? cause.message : "Prediction failed safely."); }
  }

  async function submitFeedback() {
    if (!predictionId || !feedback || !projectId) return;
    setFeedbackStatus("Saving feedback…");
    const response = await fetch(`/dashboard/api/v1/predictions/${encodeURIComponent(predictionId)}/feedback`, {
      method: "POST", headers: { "Content-Type": "application/json" }, credentials: "same-origin",
      body: JSON.stringify({ rating: feedback === "correct" ? 5 : 1, verdict: feedback }),
    });
    if (!response.ok) { setFeedbackStatus("Feedback could not be saved."); return; }
    setFeedbackStatus("Feedback saved.");
  }

  return <section aria-labelledby="playground-heading" className="space-y-5 rounded-2xl border bg-card p-5 shadow-sm">
    <div><p className="text-sm font-medium text-primary">Local inference</p><h2 id="playground-heading" className="text-xl font-semibold">Playground</h2><p className="mt-1 text-sm text-muted-foreground">Upload one image to inspect a trained model. Images are sent only to the authorized inference endpoint.</p></div>
    <label className="block text-sm font-medium" htmlFor="playground-model">Model</label>
    <select id="playground-model" value={modelId} onChange={(event) => setModelId(event.target.value)} className="w-full rounded-md border bg-background px-3 py-2" disabled={!models.length}>
      {!models.length && <option value="">No trained models available</option>}
      {models.map((model) => <option key={model.id} value={model.id}>{model.name} · {model.architecture}{model.runId ? ` · ${model.runId}` : ""}</option>)}
    </select>
    <div role="button" tabIndex={0} onClick={() => inputRef.current?.click()} onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") inputRef.current?.click(); }} onDragOver={(event) => event.preventDefault()} onDrop={onDrop} className="flex min-h-40 cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed p-5 text-center focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
      {preview ? <Illustration src={preview} alt={`Selected ${file?.name ?? "image"}`} className="max-h-48 rounded-lg object-contain" width={640} height={480} /> : <><span className="font-medium">Drop an image here</span><span className="mt-1 text-sm text-muted-foreground">or press Enter to browse · JPEG or PNG up to 10 MB</span></>}
      <input ref={inputRef} type="file" accept={ACCEPTED.join(",")} onChange={onFileChange} className="sr-only" aria-label="Choose an image" />
    </div>
    {file && <div className="flex items-center justify-between gap-3 text-sm"><span className="truncate">{file.name}</span><button type="button" className="underline" onClick={() => { if (preview) URL.revokeObjectURL(preview); setFile(null); setPreview(null); setPredictions([]); }}>Remove</button></div>}
    {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
    <button type="button" disabled={!canRun || status === "running"} onClick={run} className="rounded-md bg-primary px-4 py-2 text-primary-foreground disabled:cursor-not-allowed disabled:opacity-50">{status === "running" ? "Running…" : "Run prediction"}</button>
    {status === "running" && <p role="status" className="text-sm text-muted-foreground">Running inference…</p>}
    {!!predictions.length && <div aria-live="polite" className="space-y-3"><div className="flex items-center justify-between"><h3 className="font-medium">Predictions</h3>{latencyMs !== null && <span className="text-sm text-muted-foreground">{latencyMs} ms client time</span>}</div>{predictionWarning && <p role="alert" className="text-sm text-muted-foreground">{predictionWarning}</p>}{predictions.map((prediction) => <div key={prediction.label} className="space-y-1"><div className="flex justify-between text-sm"><span>{prediction.label}</span><span>{Math.round(prediction.probability * 100)}%</span></div><div className="h-2 rounded-full bg-muted"><div className="h-2 rounded-full bg-primary" style={{ width: `${Math.max(0, Math.min(100, prediction.probability * 100))}%` }} /></div></div>)}<fieldset className="flex gap-4 text-sm"><legend className="sr-only">Was this prediction correct?</legend><label><input type="radio" name="prediction-feedback" checked={feedback === "correct"} onChange={() => setFeedback("correct")} /> Correct</label><label><input type="radio" name="prediction-feedback" checked={feedback === "incorrect"} onChange={() => setFeedback("incorrect")} /> Incorrect</label></fieldset><button type="button" disabled={!feedback || !predictionId} onClick={() => void submitFeedback()} className="rounded-md border px-3 py-2 text-sm disabled:opacity-50">Submit feedback</button>{feedbackStatus && <p role="status" className="text-sm text-muted-foreground">{feedbackStatus}</p>}</div>}
  </section>;
}
