"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { Check, ChevronLeft, ChevronRight, Plus, Sparkles, Trash2 } from "lucide-react";
import { Illustration } from "@/components/illustration";
import { analyzeDraft, confirmAnalysis, createDraft, getDraft, updateDraft, wizardError, type AnalysisEnvelope, type DraftResponse } from "@/lib/wizard/api";
import { ARCHITECTURES, cleanInputs, fromApiArchitectures, initialInputs, validateArchitectures, validateForDraft, type FieldErrors, type WizardInputs } from "@/lib/wizard/validation";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import { browserAuth } from "@/lib/auth/browser";

const steps = ["Define your project", "Intelligent analysis", "Choose architectures", "Review & start"];

function emitViora(name: string, priority = 3, durationMs?: number) {
  if (typeof window !== "undefined") window.dispatchEvent(new CustomEvent("viora:event", { detail: { name, priority, durationMs } }));
}

function initialFromDraft(draft: DraftResponse): WizardInputs {
  return { name: draft.name, classes: draft.classes.map(({ name, description }) => ({ name, description })), selected_architectures: fromApiArchitectures(draft.architectures) };
}

export default function NewProjectPage() {
  const router = useRouter();
  const [step, setStep] = useState(0);
  const [inputs, setInputs] = useState<WizardInputs>(initialInputs);
  const [draft, setDraft] = useState<DraftResponse | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisEnvelope | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [analysisBusy, setAnalysisBusy] = useState(false);
  const [submitBusy, setSubmitBusy] = useState(false);
  const [localDraftKey, setLocalDraftKey] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    async function restore() {
      const auth = browserAuth();
      const { data } = auth ? await auth.auth.getUser() : { data: { user: null } };
      if (!active) return;
      const userId = data.user?.id;
      const userDraftKey = userId ? `clasviora-local-draft:${userId}` : null;
      setLocalDraftKey(userDraftKey);
      const queryId = new URLSearchParams(window.location.search).get("draft");
      const storedId = sessionStorage.getItem("clasviora-active-draft");
      const id = queryId || storedId;
      if (!id) {
        if (!userDraftKey) return;
        try {
          const local = JSON.parse(localStorage.getItem(userDraftKey) ?? "null") as { inputs?: WizardInputs; step?: number } | null;
          if (local?.inputs) { setInputs(local.inputs); setStep(typeof local.step === "number" ? Math.max(0, Math.min(3, local.step)) : 0); setNotice("A local draft was restored. It has not been synchronized."); }
        } catch { /* Invalid local drafts are ignored. */ }
        return;
      }
      getDraft(id).then((loaded) => {
        if (!active) return;
        setDraft(loaded); setInputs(initialFromDraft(loaded)); setAnalysis(loaded.analysis);
        if (loaded.analysis?.confirmed_at) setStep(1);
      }).catch(() => { sessionStorage.removeItem("clasviora-active-draft"); });
    }
    void restore();
    return () => { active = false; };
  }, []);

  const currentErrors = useMemo(() => ({ ...validateForDraft(inputs), ...(step === 2 ? validateArchitectures(inputs) : {}) }), [inputs, step]);
  const blockingIssues = analysis?.result.issues.filter((issue) => issue.severity === "blocking") ?? [];
  const analysisConfirmed = Boolean(analysis?.confirmed_at && analysis.input_version === draft?.input_version);

  function updateInput<K extends keyof WizardInputs>(key: K, value: WizardInputs[K]) {
    setInputs((current) => {
      const next = { ...current, [key]: value };
      if (localDraftKey) {
        try { localStorage.setItem(localDraftKey, JSON.stringify({ inputs: next, step })); } catch { /* Local drafts are best effort. */ }
      }
      return next;
    });
    setNotice(null);
    if (key === "name" || key === "classes") { setAnalysis(null); if (draft) setDraft({ ...draft, analysis: null }); }
  }

  async function persist(nextInputs = inputs, selected = nextInputs.selected_architectures) {
    const cleaned = cleanInputs({ ...nextInputs, selected_architectures: selected });
    if (!draft) {
      const created = await createDraft(cleaned);
      setDraft(created); setInputs(initialFromDraft(created)); setAnalysis(created.analysis);
      sessionStorage.setItem("clasviora-active-draft", created.id);
      if (localDraftKey) localStorage.removeItem(localDraftKey);
      window.history.replaceState(null, "", `/dashboard/projects/new?draft=${created.id}`);
      return created;
    }
    const saved = await updateDraft(draft.id, draft.revision, cleaned);
    if (localDraftKey) localStorage.removeItem(localDraftKey);
    setDraft(saved); setInputs(initialFromDraft(saved)); setAnalysis(saved.analysis);
    return saved;
  }

  async function next() {
    setNotice(null);
    if (step === 0) {
      const detailErrors = validateForDraft(inputs);
      if (Object.keys(detailErrors).length) return;
      setBusy(true);
      try { await persist(); setStep(1); emitViora("Requirements editing", 3, 1600); }
      catch (error) { setNotice(wizardError(error)); } finally { setBusy(false); }
      return;
    }
    if (step === 1) {
      if (!analysisConfirmed || blockingIssues.length) { setNotice(blockingIssues.length ? "Resolve blocking analysis issues before continuing." : "Run and confirm the current analysis before continuing."); return; }
      setBusy(true);
      try { await persist(); setStep(2); emitViora("Architecture guidance", 3, 2400); }
      catch (error) { setNotice(wizardError(error)); } finally { setBusy(false); }
      return;
    }
    if (step === 2) {
      const architectureErrors = validateArchitectures(inputs);
      if (Object.keys(architectureErrors).length || !draft) return;
      setBusy(true);
      try { await persist(inputs, inputs.selected_architectures); setStep(3); }
      catch (error) { setNotice(wizardError(error)); } finally { setBusy(false); }
    }
  }

  function back() { setNotice(null); setStep((value) => Math.max(0, value - 1)); }

  async function runAnalysis() {
    if (!draft) return;
    setAnalysisBusy(true); setNotice(null); emitViora("Analysis started", 4, 0);
    try {
      const result = await analyzeDraft(draft.id); setAnalysis(result);
      if (result.result.issues.some((issue) => issue.severity === "blocking")) emitViora("Error", 5, 3200); else emitViora("Success", 4, 3000);
    } catch (error) { setNotice(wizardError(error)); emitViora("Error", 5, 3200); } finally { setAnalysisBusy(false); }
  }

  async function acceptAnalysis() {
    if (!draft || !analysis || blockingIssues.length) return;
    setAnalysisBusy(true); setNotice(null);
    try { const confirmed = await confirmAnalysis(draft.id); setAnalysis(confirmed); setDraft({ ...draft, analysis: confirmed }); emitViora("Success", 4, 2600); }
    catch (error) { setNotice(wizardError(error)); } finally { setAnalysisBusy(false); }
  }

  async function startProcessing() {
    if (!draft || !analysisConfirmed || !inputs.selected_architectures.length) return;
    setSubmitBusy(true); setNotice(null);
    try {
      await dashboardRequest(`/projects/${encodeURIComponent(draft.id)}/processing`, { method: "POST", headers: { "Idempotency-Key": crypto.randomUUID() }, body: {} });
      emitViora("Project submitted", 5, 3200); router.push(`/dashboard/projects/${draft.id}`);
    } catch (error) { setNotice(wizardError(error)); emitViora("Error", 5, 3200); } finally { setSubmitBusy(false); }
  }

  return <div className="wizard-page app-stack">
    <div className="app-page-head"><div><span className="eyebrow">Create Project</span><h1>Build a project with clarity</h1><p>Define your classes, review an AI-assisted analysis, then choose the architectures you want to evaluate.</p></div><Link href="/dashboard/projects">Exit to My Projects</Link></div>
    <ol className="wizard-progress" aria-label="Project creation steps">{steps.map((label, index) => <li key={label} className={index === step ? "is-current" : index < step ? "is-complete" : ""}><span aria-hidden="true">{index < step ? <Check size={14} /> : index + 1}</span><strong>{label}</strong></li>)}</ol>
    {notice && <div className="app-state wizard-alert" role="alert">{notice}</div>}
    {step === 0 && <DefineStep inputs={inputs} errors={currentErrors} onChange={updateInput} />}
    {step === 1 && <AnalysisStep analysis={analysis} busy={analysisBusy} confirmed={analysisConfirmed} onAnalyze={runAnalysis} onConfirm={acceptAnalysis} onEdit={() => setStep(0)} />}
    {step === 2 && <ArchitectureStep selected={inputs.selected_architectures} error={currentErrors.selected_architectures} recommendations={analysis?.result.recommendations ?? []} onChange={(selected) => updateInput("selected_architectures", selected)} />}
    {step === 3 && <ReviewStep inputs={inputs} analysis={analysis} onEdit={setStep} onSubmit={startProcessing} busy={submitBusy} />}
    <div className="wizard-actions"><button className="app-button" type="button" onClick={back} disabled={step === 0 || busy || analysisBusy || submitBusy}><ChevronLeft size={17} aria-hidden="true" /> Back</button>{step < 3 && <button className="app-button app-button-primary" type="button" onClick={() => void next()} disabled={busy || analysisBusy}>{busy ? "Saving…" : "Next"}<ChevronRight size={17} aria-hidden="true" /></button>}</div>
  </div>;
}

function DefineStep({ inputs, errors, onChange }: { inputs: WizardInputs; errors: FieldErrors; onChange: <K extends keyof WizardInputs>(key: K, value: WizardInputs[K]) => void }) {
  const updateClass = (index: number, key: "name" | "description", value: string) => onChange("classes", inputs.classes.map((item, itemIndex) => itemIndex === index ? { ...item, [key]: value } : item));
  return <section className="wizard-panel" aria-labelledby="define-heading"><div className="wizard-section-head"><div><p className="wizard-kicker">Step 1</p><h2 id="define-heading">Define your project</h2><p>Give each class a name and describe the visible traits that distinguish it.</p></div><Sparkles aria-hidden="true" /></div>
    <label className="app-field">Project name<input value={inputs.name} maxLength={80} onChange={(event) => onChange("name", event.target.value)} aria-invalid={Boolean(errors.name)} aria-describedby={errors.name ? "project-name-error" : undefined} placeholder="e.g. Garden birds" />{errors.name && <span id="project-name-error" className="app-field-error">{errors.name}</span>}</label>
    <div className="wizard-class-head"><div><h3>Image classes</h3><p className="app-muted">Use 2–5 classes. Descriptions must be 20–500 characters.</p></div><span>{inputs.classes.length}/5</span></div>
    <div className="wizard-class-list">{inputs.classes.map((item, index) => <fieldset className="wizard-class" key={index}><legend>Class {index + 1}</legend><button className="wizard-remove" type="button" onClick={() => onChange("classes", inputs.classes.filter((_, itemIndex) => itemIndex !== index))} disabled={inputs.classes.length <= 2} aria-label={`Remove class ${index + 1}`}><Trash2 size={16} aria-hidden="true" /></button><label className="app-field">Class name<input value={item.name} maxLength={100} onChange={(event) => updateClass(index, "name", event.target.value)} aria-invalid={Boolean(errors[`classes.${index}.name`])} />{errors[`classes.${index}.name`] && <span className="app-field-error">{errors[`classes.${index}.name`]}</span>}</label><label className="app-field">Visible description<textarea value={item.description} maxLength={500} rows={3} onChange={(event) => updateClass(index, "description", event.target.value)} aria-invalid={Boolean(errors[`classes.${index}.description`])} />{errors[`classes.${index}.description`] && <span className="app-field-error">{errors[`classes.${index}.description`]}</span>}</label></fieldset>)}</div>
    <button className="app-button" type="button" onClick={() => onChange("classes", [...inputs.classes, { name: "", description: "" }])} disabled={inputs.classes.length >= 5}><Plus size={17} aria-hidden="true" /> Add class</button>{errors.classes && <p className="app-field-error" role="alert">{errors.classes}</p>}
  </section>;
}

function AnalysisStep({ analysis, busy, confirmed, onAnalyze, onConfirm, onEdit }: { analysis: AnalysisEnvelope | null; busy: boolean; confirmed: boolean; onAnalyze: () => void; onConfirm: () => void; onEdit: () => void }) {
  const blocking = analysis?.result.issues.filter((issue) => issue.severity === "blocking") ?? [];
  return <section className="wizard-panel" aria-labelledby="analysis-heading"><div className="wizard-section-head"><div><p className="wizard-kicker">Step 2</p><h2 id="analysis-heading">Intelligent analysis</h2><p>Gemini checks clarity, overlap and visual feasibility. Generated text is advisory and must be reviewed.</p></div><Sparkles aria-hidden="true" /></div>{!analysis ? <div className="wizard-empty"><Illustration src="/illustrations/ai-analyzing-project.svg" alt="" width={180} height={140} /><p>No analysis has been run for this draft.</p><button className="app-button app-button-primary" type="button" onClick={onAnalyze} disabled={busy}>{busy ? "Analysing…" : "Analyse with Gemini"}</button></div> : <><div className={`wizard-feasibility feasibility-${analysis.result.feasibility}`}><strong>{analysis.result.feasibility === "green" ? "Looks feasible" : analysis.result.feasibility === "orange" ? "Review recommended" : "Blocking issues found"}</strong><p>{analysis.result.summary}</p></div><div className="wizard-issues">{analysis.result.issues.map((issue, index) => <article className={`wizard-issue issue-${issue.severity}`} key={`${issue.kind}-${index}`}><strong>{issue.severity === "blocking" ? "Blocking" : "Advisory"}: {issue.kind.replaceAll("_", " ")}</strong><p>{issue.message}</p><small>Suggestion: {issue.suggestion}</small></article>)}</div><div className="wizard-analysis-grid">{analysis.result.classes.map((item) => <article key={item.class_index}><h3>{item.normalized_label}</h3><p>{item.visual_criteria.join(" ")}</p><small>Estimated target: {item.target_images_min}–{item.target_images_max} images</small></article>)}</div><div className="wizard-actions wizard-inner-actions"><button className="app-button" type="button" onClick={onEdit}>Edit definitions</button>{blocking.length ? <span className="app-muted">Resolve blocking issues before confirmation.</span> : <button className="app-button app-button-primary" type="button" onClick={onConfirm} disabled={busy || confirmed}>{confirmed ? "Analysis confirmed" : "Confirm analysis"}</button>}<button className="app-button" type="button" onClick={onAnalyze} disabled={busy}>{busy ? "Analysing…" : "Run again"}</button></div></>}</section>;
}

function ArchitectureStep({ selected, error, recommendations, onChange }: { selected: WizardInputs["selected_architectures"]; error?: string; recommendations: Array<{ architecture: string; reason: string }>; onChange: (value: WizardInputs["selected_architectures"]) => void }) {
  return <section className="wizard-panel" aria-labelledby="architecture-heading"><div className="wizard-section-head"><div><p className="wizard-kicker">Step 3</p><h2 id="architecture-heading">Choose architectures</h2><p>Select one or more approved architectures. Recommendations are guidance, not a restriction.</p></div></div><div className="wizard-architecture-grid">{ARCHITECTURES.map((item) => { const isSelected = selected.includes(item.id); const recommendation = recommendations.find((entry) => entry.architecture === item.api); return <label className={`wizard-architecture ${isSelected ? "is-selected" : ""}`} key={item.id}><input type="checkbox" checked={isSelected} onChange={() => onChange(isSelected ? selected.filter((value) => value !== item.id) : [...selected, item.id])} /><span className="wizard-architecture-check" aria-hidden="true">{isSelected && <Check size={14} />}</span><Illustration src={`/illustrations/Architectures/${item.illustration}`} alt="" width={180} height={120} /><span><strong>{item.name}</strong>{recommendation && <em>Recommended</em>}<small>{item.tradeoff}</small>{recommendation && <small>Why: {recommendation.reason}</small>}</span></label>; })}</div>{error && <p className="app-field-error" role="alert">{error}</p>}</section>;
}

function ReviewStep({ inputs, analysis, onEdit, onSubmit, busy }: { inputs: WizardInputs; analysis: AnalysisEnvelope | null; onEdit: (step: number) => void; onSubmit: () => void; busy: boolean }) {
  return <section className="wizard-panel" aria-labelledby="review-heading"><div className="wizard-section-head"><div><p className="wizard-kicker">Step 4</p><h2 id="review-heading">Review and start processing</h2><p>Check the draft before submission. Processing remains unavailable until the worker service is configured.</p></div></div><div className="wizard-review-grid"><article><h3>Project</h3><p><strong>{inputs.name}</strong></p><button className="wizard-text-button" type="button" onClick={() => onEdit(0)}>Edit project and classes</button></article><article><h3>Classes</h3><ul>{inputs.classes.map((item) => <li key={item.name}><strong>{item.name}</strong><span>{item.description}</span></li>)}</ul></article><article><h3>Analysis</h3><p>{analysis?.result.summary}</p><small>Difficulty and targets are estimates; no collection occurs in this step.</small><button className="wizard-text-button" type="button" onClick={() => onEdit(1)}>Review analysis</button></article><article><h3>Architectures</h3><ul>{inputs.selected_architectures.map((id) => <li key={id}>{ARCHITECTURES.find((item) => item.id === id)?.name}</li>)}</ul><button className="wizard-text-button" type="button" onClick={() => onEdit(2)}>Change selection</button></article></div><div className="wizard-submit"><button className="app-button app-button-primary" type="button" onClick={onSubmit} disabled={busy}>{busy ? "Submitting…" : "Start processing"}</button><p className="app-muted">If the worker is unavailable, your confirmed draft is preserved and no fake job is created.</p></div></section>;
}
