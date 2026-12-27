"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import { Check, ChevronLeft, ChevronRight, Plus, Sparkles, Trash2 } from "lucide-react";
import { Illustration } from "@/components/illustration";
import { analyzeDraft, confirmAnalysis, createDraft, getDraft, updateDraft, wizardError, type AnalysisEnvelope, type DraftResponse } from "@/lib/wizard/api";
import { ARCHITECTURES, cleanInputs, fromApiArchitectures, initialInputs, validateArchitectures, validateForDraft, type FieldErrors, type WizardInputs } from "@/lib/wizard/validation";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import { browserAuth } from "@/lib/auth/browser";

const steps = ["Define your project", "Choose architectures", "Review & start"];
const stepTips = [
  "Tip: Describe visible traits so image classes are easier to tell apart.",
  "Tip: Choose the architectures you want to compare.",
  "Tip: Confirm your project details before processing begins.",
];

function emitViora(name: string, priority = 3, durationMs?: number) {
  if (typeof window !== "undefined") window.dispatchEvent(new CustomEvent("viora:event", { detail: { name, priority, durationMs } }));
}

function initialFromDraft(draft: DraftResponse): WizardInputs {
  return { name: draft.name, classes: draft.classes.map(({ name, description }) => ({ name, description })), selected_architectures: fromApiArchitectures(draft.architectures) };
}

export default function NewProjectPage() {
  const router = useRouter();
  const [step, setStep] = useState(0);
  const [showDetailsErrors, setShowDetailsErrors] = useState(false);
  const [inputs, setInputs] = useState<WizardInputs>(initialInputs);
  const [draft, setDraft] = useState<DraftResponse | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisEnvelope | null>(null);
  const [notice, setNotice] = useState<{ kind: "info" | "error"; message: string } | null>(null);
  const infoOkRef = useRef<HTMLButtonElement>(null);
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
          if (local?.inputs) { setInputs(local.inputs); setStep(local.step === 1 || local.step === 2 ? local.step : 0); setNotice({ kind: "info", message: "A local draft was restored. It has not been synchronized." }); }
        } catch { /* Invalid local drafts are ignored. */ }
        return;
      }
      getDraft(id).then((loaded) => {
        if (!active) return;
        setDraft(loaded); setInputs(initialFromDraft(loaded)); setAnalysis(loaded.analysis); setStep(loaded.wizard_step);
      }).catch((error: unknown) => {
        if (!active) return;
        const status = error && typeof error === "object" && "status" in error ? Number(error.status) : undefined;
        if (status === 404 || status === 409) {
          sessionStorage.removeItem("clasviora-active-draft");
          const currentUrl = new URL(window.location.href);
          if (currentUrl.searchParams.get("draft") === id) {
            currentUrl.searchParams.delete("draft");
            window.history.replaceState(null, "", `${currentUrl.pathname}${currentUrl.search}${currentUrl.hash}`);
          }
          setDraft(null); setInputs(initialInputs); setAnalysis(null); setStep(0);
          setNotice({ kind: "info", message: "This project is no longer an editable draft. Start a new project instead." });
          return;
        }
        setNotice({ kind: "error", message: wizardError(error) });
      });
    }
    void restore();
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!notice) return;
    infoOkRef.current?.focus();
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key === "Escape") setNotice(null);
    }
    document.addEventListener("keydown", closeOnEscape);
    return () => document.removeEventListener("keydown", closeOnEscape);
  }, [notice]);

  const currentErrors = useMemo(() => ({ ...(showDetailsErrors ? validateForDraft(inputs) : {}), ...(step === 1 ? validateArchitectures(inputs) : {}) }), [inputs, step, showDetailsErrors]);
  const blockingIssues = analysis?.result.issues.filter((issue) => issue.severity === "blocking") ?? [];
  const analysisNeedsAttention = Boolean(analysis && (analysis.result.feasibility === "red" || blockingIssues.length));
  const analysisConfirmed = Boolean(analysis?.confirmed_at && analysis.input_version === draft?.input_version);
  const progressPercent = Math.round((step / (steps.length - 1)) * 66.667);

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

  async function persist(nextInputs = inputs, selected = nextInputs.selected_architectures, wizardStep?: 0 | 1 | 2) {
    const cleaned = cleanInputs({ ...nextInputs, selected_architectures: selected });
    if (!draft) {
      const created = await createDraft(cleaned);
      setDraft(created); setInputs(initialFromDraft(created)); setAnalysis(created.analysis);
      sessionStorage.setItem("clasviora-active-draft", created.id);
      if (localDraftKey) localStorage.removeItem(localDraftKey);
      window.history.replaceState(null, "", `/dashboard/projects/new?draft=${created.id}`);
      return created;
    }
    const saved = await updateDraft(draft.id, draft.revision, cleaned, wizardStep);
    if (localDraftKey) localStorage.removeItem(localDraftKey);
    setDraft(saved); setInputs(initialFromDraft(saved)); setAnalysis(saved.analysis);
    return saved;
  }

  async function next() {
    setNotice(null);
    if (step === 0) {
      const detailErrors = validateForDraft(inputs);
      setShowDetailsErrors(Object.keys(detailErrors).length > 0);
      if (Object.keys(detailErrors).length) return;
      setBusy(true); setAnalysisBusy(true); emitViora("Analysis started", 4, 0);
      try {
        const saved = await persist();
        const controller = new AbortController();
        const analysisTimeout = window.setTimeout(() => controller.abort(), 30_000);
        let result: AnalysisEnvelope;
        try { result = await analyzeDraft(saved.id, controller.signal); }
        finally { window.clearTimeout(analysisTimeout); }
        setAnalysis(result); setDraft({ ...saved, analysis: result });
        if (result.result.feasibility === "red" || result.result.issues.some((issue) => issue.severity === "blocking")) {
          setNotice({ kind: "error", message: "The automatic analysis found issues to resolve. Review the findings below, update your definitions, then continue to run the analysis again." });
          emitViora("Error", 5, 3200);
          return;
        }
        const confirmed = await confirmAnalysis(saved.id);
        const advanced = await updateDraft(saved.id, saved.revision, { selected_architectures: inputs.selected_architectures }, 1);
        setAnalysis(advanced.analysis ?? confirmed); setDraft(advanced); setInputs(initialFromDraft(advanced)); setStep(1);
        emitViora("Architecture guidance", 3, 2400);
      } catch (error) { setNotice({ kind: "error", message: wizardError(error) }); emitViora("Error", 5, 3200); }
      finally { setBusy(false); setAnalysisBusy(false); }
      return;
    }
    if (step === 1) {
      const architectureErrors = validateArchitectures(inputs);
      if (Object.keys(architectureErrors).length || !draft) return;
      setBusy(true);
      try { await persist(inputs, inputs.selected_architectures, 2); setStep(2); }
      catch (error) { setNotice({ kind: "error", message: wizardError(error) }); } finally { setBusy(false); }
    }
  }

  async function goToStep(target: number) {
    if (target < 0 || target > 2 || target === step || busy) return;
    setNotice(null);
    if (!draft) { setStep(target); return; }
    setBusy(true);
    try {
      const nextArchitectures = target === 0 ? [] : inputs.selected_architectures;
      await persist({ ...inputs, selected_architectures: nextArchitectures }, nextArchitectures, target as 0 | 1 | 2);
      setStep(target);
    } catch (error) { setNotice({ kind: "error", message: wizardError(error) }); }
    finally { setBusy(false); }
  }

  function back() { void goToStep(Math.max(0, step - 1)); }

  async function saveReviewDraft() {
    if (!draft || busy || submitBusy) return;
    setBusy(true); setNotice(null);
    try { await persist(inputs, inputs.selected_architectures, 2); setNotice({ kind: "info", message: "Draft saved. You can return to it from My Projects." }); }
    catch (error) { setNotice({ kind: "error", message: wizardError(error) }); }
    finally { setBusy(false); }
  }

  async function startProcessing() {
    if (!draft || !analysisConfirmed || !inputs.selected_architectures.length) return;
    setSubmitBusy(true); setNotice(null);
    try {
      await dashboardRequest(`/projects/${encodeURIComponent(draft.id)}/processing`, { method: "POST", headers: { "Idempotency-Key": crypto.randomUUID() }, body: {} });
      sessionStorage.removeItem("clasviora-active-draft");
      const preferredArchitecture = ARCHITECTURES.find((item) => item.id === inputs.selected_architectures[0])?.id;
      emitViora("Project submitted", 5, 3200);
      router.push(`/dashboard/projects/${encodeURIComponent(draft.id)}/processing${preferredArchitecture ? `?architecture=${encodeURIComponent(preferredArchitecture)}` : ""}`);
    } catch (error) { setNotice({ kind: "error", message: wizardError(error) }); emitViora("Error", 5, 3200); } finally { setSubmitBusy(false); }
  }

  return <div className="wizard-page app-stack">
    <div className="app-page-head"><div><span className="eyebrow">Create Project</span><h1>Build a project with clarity</h1><p>Define your classes, get automatic AI analysis, then choose the architectures you want to evaluate.</p></div><Link href="/dashboard/projects">Exit to My Projects</Link></div>
    <div className="wizard-progress-card"><ol className="wizard-progress" aria-label="Project creation steps" style={{ "--wizard-progress": `${progressPercent}%` } as CSSProperties}>{steps.map((label, index) => <li key={label} className={index === step ? "is-current" : index < step ? "is-complete" : ""} aria-current={index === step ? "step" : undefined}><span className="wizard-progress-node" aria-hidden="true">{index < step ? <Check size={19} /> : index + 1}</span><span className="wizard-progress-copy"><small>Step {index + 1}</small><strong>{label}</strong></span></li>)}</ol><p className="wizard-progress-tip"><Sparkles size={15} aria-hidden="true" />{stepTips[step]}</p></div>
    {notice && <div className="app-dialog-backdrop wizard-info-backdrop" role="presentation"><div className="app-dialog wizard-info-dialog" role="alertdialog" aria-modal="true" aria-labelledby="wizard-info-title" aria-describedby="wizard-info-message"><h2 id="wizard-info-title">{notice.kind === "error" ? "Please check this" : "Information"}</h2><p id="wizard-info-message">{notice.message}</p><div className="project-dialog-actions"><button ref={infoOkRef} className="app-button app-button-primary" type="button" onClick={() => setNotice(null)}>OK</button></div></div></div>}
    {step === 0 && <><DefineStep inputs={inputs} errors={currentErrors} onChange={updateInput} />{analysisNeedsAttention && analysis ? <AnalysisFindings analysis={analysis} onEdit={() => { setNotice(null); document.getElementById("define-heading")?.scrollIntoView({ behavior: "smooth", block: "start" }); }} /> : null}</>}
    {step === 1 && <ArchitectureStep selected={inputs.selected_architectures} error={currentErrors.selected_architectures} recommendations={analysis?.result.recommendations ?? []} analysis={analysis} onChange={(selected) => updateInput("selected_architectures", selected)} />}
    {step === 2 && <ReviewStep inputs={inputs} analysisConfirmed={analysisConfirmed} onEdit={(target) => void goToStep(target)} onSubmit={startProcessing} onSaveDraft={saveReviewDraft} busy={submitBusy} saving={busy} />}
    {step < 2 && <div className="wizard-actions"><button className="app-button" type="button" onClick={back} disabled={step === 0 || busy || analysisBusy || submitBusy}><ChevronLeft size={17} aria-hidden="true" /> Back</button><button className="app-button app-button-primary" type="button" onClick={() => void next()} disabled={busy || analysisBusy}>{analysisBusy ? "Analysing project…" : busy ? "Saving…" : "Continue"}<ChevronRight size={17} aria-hidden="true" /></button></div>}
  </div>;
}

function DefineStep({ inputs, errors, onChange }: { inputs: WizardInputs; errors: FieldErrors; onChange: <K extends keyof WizardInputs>(key: K, value: WizardInputs[K]) => void }) {
  const updateClass = (index: number, key: "name" | "description", value: string) => onChange("classes", inputs.classes.map((item, itemIndex) => itemIndex === index ? { ...item, [key]: value } : item));
  return <section className="wizard-panel" aria-labelledby="define-heading"><div className="wizard-section-head"><div><p className="wizard-kicker">Step 1</p><h2 id="define-heading">Define your project</h2><p>Give each class a name and describe the visible traits that distinguish it.</p></div><Sparkles aria-hidden="true" /></div>
    <label className="app-field">Project name<input value={inputs.name} maxLength={80} onChange={(event) => onChange("name", event.target.value)} aria-invalid={Boolean(errors.name)} aria-describedby={errors.name ? "project-name-error" : undefined} placeholder="e.g. Garden birds" />{errors.name && <span id="project-name-error" className="app-field-error">{errors.name}</span>}</label>
    <div className="wizard-class-head"><div><h3>Image classes</h3><p className="app-muted">Use 2–5 classes. Descriptions must be 20–500 characters.</p></div><span>{inputs.classes.length}/5</span></div>
    <div className="wizard-class-list">{inputs.classes.map((item, index) => <fieldset className="wizard-class" key={index}><legend>Class {index + 1}</legend><button className="wizard-remove" type="button" onClick={() => onChange("classes", inputs.classes.filter((_, itemIndex) => itemIndex !== index))} disabled={inputs.classes.length <= 2} aria-label={`Remove class ${index + 1}`}><Trash2 size={16} aria-hidden="true" /></button><label className="app-field">Class name<input value={item.name} maxLength={100} onChange={(event) => updateClass(index, "name", event.target.value)} aria-invalid={Boolean(errors[`classes.${index}.name`])} />{errors[`classes.${index}.name`] && <span className="app-field-error">{errors[`classes.${index}.name`]}</span>}</label><label className="app-field">Visible description<textarea value={item.description} minLength={20} maxLength={500} rows={3} onChange={(event) => updateClass(index, "description", event.target.value)} aria-invalid={Boolean(errors[`classes.${index}.description`])} aria-describedby={errors[`classes.${index}.description`] ? `class-description-error-${index}` : undefined} />{errors[`classes.${index}.description`] && <span id={`class-description-error-${index}`} className="app-field-error" role="alert">{errors[`classes.${index}.description`]}</span>}</label></fieldset>)}</div>
    <button className="app-button" type="button" onClick={() => onChange("classes", [...inputs.classes, { name: "", description: "" }])} disabled={inputs.classes.length >= 5}><Plus size={17} aria-hidden="true" /> Add class</button>{errors.classes && <p className="app-field-error" role="alert">{errors.classes}</p>}
  </section>;
}

function AnalysisFindings({ analysis, onEdit }: { analysis: AnalysisEnvelope; onEdit: () => void }) {
  return <section className="wizard-analysis-findings" aria-labelledby="analysis-findings-heading"><div className={`wizard-feasibility feasibility-${analysis.result.feasibility}`}><strong id="analysis-findings-heading">Analysis needs a project update</strong><p>{analysis.result.summary}</p></div><div className="wizard-issues">{analysis.result.issues.map((issue, index) => <article className={`wizard-issue issue-${issue.severity}`} key={`${issue.kind}-${index}`}><strong>{issue.severity === "blocking" ? "Blocking" : "Advisory"}: {issue.kind.replaceAll("_", " ")}</strong><p>{issue.message}</p><small>Suggestion: {issue.suggestion}</small></article>)}</div><div className="wizard-analysis-grid">{analysis.result.classes.map((item) => <article key={item.class_index}><h3>{item.normalized_label}</h3><p>{item.visual_criteria.join(" ")}</p><small>Initial collection target: {item.target_images_min}{item.target_images_max !== item.target_images_min ? `–${item.target_images_max}` : ""} images per class</small></article>)}</div><button className="app-button" type="button" onClick={onEdit}>Review project definitions</button></section>;
}

function ArchitectureStep({ selected, error, recommendations, analysis, onChange }: { selected: WizardInputs["selected_architectures"]; error?: string; recommendations: Array<{ architecture: string; reason: string }>; analysis: AnalysisEnvelope | null; onChange: (value: WizardInputs["selected_architectures"]) => void }) {
  return <section className="wizard-panel" aria-labelledby="architecture-heading"><div className="wizard-section-head"><div><p className="wizard-kicker">Step 2</p><h2 id="architecture-heading">Choose architectures</h2><p>Select one or more approved architectures. Recommendations are guidance, not a restriction.</p></div></div>{analysis && <div className="wizard-analysis-summary"><Sparkles size={17} aria-hidden="true" /><div><strong>Automatic analysis complete</strong><p>{analysis.result.summary}</p></div></div>}<div className="wizard-architecture-grid">{ARCHITECTURES.map((item) => { const isSelected = selected.includes(item.id); const recommendation = recommendations.find((entry) => entry.architecture === item.api); return <label className={`wizard-architecture ${isSelected ? "is-selected" : ""}`} key={item.id}><input type="checkbox" checked={isSelected} onChange={() => onChange(isSelected ? selected.filter((value) => value !== item.id) : [...selected, item.id])} /><span className="wizard-architecture-check" aria-hidden="true">{isSelected && <Check size={14} />}</span><Illustration src={`/illustrations/Architectures/${item.illustration}`} alt="" width={180} height={120} /><span><strong>{item.name}</strong>{recommendation && <em>Recommended</em>}<small>{item.tradeoff}</small>{recommendation && <small>Why: {recommendation.reason}</small>}</span></label>; })}</div>{error && <p className="app-field-error" role="alert">{error}</p>}</section>;
}

function ReviewStep({ inputs, analysisConfirmed, onEdit, onSubmit, onSaveDraft, busy, saving }: { inputs: WizardInputs; analysisConfirmed: boolean; onEdit: (step: number) => void; onSubmit: () => void; onSaveDraft: () => void; busy: boolean; saving: boolean }) {
  const startDisabled = busy || saving || !analysisConfirmed || inputs.selected_architectures.length === 0;
  const startHelp = !analysisConfirmed ? "Confirm the current analysis before processing. Return to project details and continue." : inputs.selected_architectures.length === 0 ? "Choose at least one architecture before processing." : null;
  return <section className="wizard-panel wizard-review-form" aria-labelledby="review-heading"><header className="wizard-review-header"><h2 id="review-heading">Review your project</h2><p>Confirm the project details and selected architectures before processing.</p></header>
      <div className="wizard-review-sections"><section className="wizard-review-section"><div className="wizard-review-section-head"><div><h3>Project information</h3><p>Name and classes used to define the model’s labels.</p></div><button type="button" className="wizard-text-button" onClick={() => onEdit(0)}>Edit</button></div><div className="wizard-review-project-name">{inputs.name}</div><div className="wizard-review-class-list">{inputs.classes.map((item, index) => <article key={`${item.name}-${index}`}><span>Class {index + 1}</span><strong>{item.name}</strong><p>{item.description}</p></article>)}</div></section>
        <section className="wizard-review-section"><div className="wizard-review-section-head"><div><h3>Selected architectures</h3><p>Each selected model will be trained and evaluated for this project.</p></div><button type="button" className="wizard-text-button" onClick={() => onEdit(1)}>Edit</button></div><ul className="wizard-review-architectures">{inputs.selected_architectures.map((id) => <li key={id}><Check size={15} aria-hidden="true" />{ARCHITECTURES.find((item) => item.id === id)?.name ?? id}</li>)}</ul></section></div>
      {startHelp && <p className="app-muted wizard-submit-help" role="status">{startHelp}</p>}
      <footer className="wizard-review-footer"><button className="app-button" type="button" onClick={() => onEdit(1)} disabled={busy || saving}><ChevronLeft size={16} />Back</button><button className="app-button" type="button" onClick={onSaveDraft} disabled={busy || saving}>{saving ? "Saving…" : "Save as draft"}</button><button className="app-button app-button-primary" type="button" onClick={onSubmit} disabled={startDisabled}>{busy ? "Submitting…" : "Start processing"}<ChevronRight size={16} /></button></footer>
  </section>;
}
