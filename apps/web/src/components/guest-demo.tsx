"use client";

import { useRef, useState, type FormEvent } from "react";
import { ArrowRight, Plus, RotateCcw, Trash2 } from "lucide-react";
import { architectures } from "@/lib/site-data";
import { Button } from "@/components/ui/button";
import { validateGuestDemo } from "@/lib/validation";

type ClassEntry = { id: number; name: string; description: string };
type Preview = { projectName: string; classes: { name: string; description: string }[]; architectures: string[] };
const blankClasses = (): ClassEntry[] => [{ id: 1, name: "", description: "" }, { id: 2, name: "", description: "" }];

export function GuestDemo() {
  const [projectName, setProjectName] = useState("");
  const [classes, setClasses] = useState<ClassEntry[]>(blankClasses);
  const [selected, setSelected] = useState<string[]>([]);
  const [errors, setErrors] = useState<string[]>([]);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [registerNotice, setRegisterNotice] = useState(false);
  const nextId = useRef(3);

  function updateClass(id: number, key: "name" | "description", value: string) {
    setClasses((current) => current.map((entry) => entry.id === id ? { ...entry, [key]: value } : entry));
    setPreview(null);
    setErrors([]);
  }

  function toggleArchitecture(name: string) {
    setSelected((current) => current.includes(name) ? current.filter((item) => item !== name) : [...current, name]);
    setPreview(null);
    setErrors([]);
  }

  function reset() {
    setProjectName("");
    setClasses(blankClasses());
    setSelected([]);
    setErrors([]);
    setPreview(null);
    setRegisterNotice(false);
    nextId.current = 3;
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setRegisterNotice(false);
    const problems = validateGuestDemo(projectName, classes, selected);
    setErrors(problems);
    if (problems.length) { setPreview(null); return; }
    setPreview({
      projectName: projectName.trim(),
      classes: classes.map(({ name, description }) => ({ name: name.trim(), description: description.trim() })),
      architectures: selected,
    });
  }

  return <section id="demo" className="section section-anchor demo-section"><div className="container demo-layout">
    <div className="demo-intro"><span className="eyebrow">Browser-only guest demo</span><h2>Shape a model idea before signing up.</h2><p>Enter class names and visual descriptions, then preview your choices. This form stays in your browser. It does not call Gemini, collect images, create a project, or train a model.</p><div className="demo-guard"><ArrowRight size={17} aria-hidden="true" /><span>Real training will require an account and a connected backend.</span></div></div>
    <div className="demo-panel"><form onSubmit={submit} noValidate>
      <div className="form-heading"><h3>Project outline</h3><button type="button" onClick={reset}><RotateCcw size={15} aria-hidden="true" /> Reset</button></div>
      <label className="field"><span>Project name</span><input value={projectName} onChange={(event) => { setProjectName(event.target.value); setPreview(null); setErrors([]); }} maxLength={80} placeholder="e.g. Leaf condition classifier" autoComplete="off" /></label>
      <div className="class-fields"><div className="class-fields-heading"><h4>Classes</h4><span>2–10 distinct categories</span></div>{classes.map((entry, index) => <fieldset key={entry.id} className="class-entry"><legend>Class {index + 1}</legend><div className="class-entry-head"><span>Describe what should be visible in the image.</span>{classes.length > 2 && <button type="button" aria-label={`Remove class ${index + 1}`} onClick={() => { setClasses((current) => current.filter((item) => item.id !== entry.id)); setPreview(null); setErrors([]); }}><Trash2 size={16} aria-hidden="true" /> Remove</button>}</div><label className="field"><span>Class name</span><input value={entry.name} onChange={(event) => updateClass(entry.id, "name", event.target.value)} maxLength={50} placeholder={index === 0 ? "Healthy leaf" : "Diseased leaf"} /></label><label className="field"><span>Visual description</span><textarea value={entry.description} onChange={(event) => updateClass(entry.id, "description", event.target.value)} maxLength={500} rows={2} placeholder="Describe visible details that distinguish this class" /></label></fieldset>)}
        <Button type="button" variant="outline" size="small" disabled={classes.length >= 10} onClick={() => { setClasses((current) => [...current, { id: nextId.current++, name: "", description: "" }]); setPreview(null); setErrors([]); }}><Plus size={16} aria-hidden="true" /> Add class</Button>
      </div>
      <fieldset className="architecture-choice"><legend>Architectures to preview</legend><p>Select at least one. No training starts here.</p><div>{architectures.map((item) => <label key={item.name}><input type="checkbox" checked={selected.includes(item.name)} onChange={() => toggleArchitecture(item.name)} /><span>{item.name}</span></label>)}</div></fieldset>
      {errors.length > 0 && <div className="form-errors" role="alert"><strong>Please fix:</strong><ul>{errors.map((error) => <li key={error}>{error}</li>)}</ul></div>}
      <div className="form-actions"><Button type="submit">Preview selections <ArrowRight size={16} aria-hidden="true" /></Button></div>
    </form>
    <div className="preview-result" aria-live="polite">{preview ? <><span className="panel-label">Local preview only</span><h4>{preview.projectName}</h4><p>{preview.classes.length} described classes · {preview.architectures.length} selected architecture{preview.architectures.length === 1 ? "" : "s"}</p><ul>{preview.classes.map((item) => <li key={item.name}><strong>{item.name}:</strong> {item.description}</li>)}</ul><p className="selected-list">Selected: {preview.architectures.join(", ")}</p><p className="preview-disclaimer">No data was sent or saved. Registration and model training are not available yet.</p><Button type="button" variant="outline" size="small" onClick={() => setRegisterNotice(true)}>Register to train later</Button>{registerNotice && <p className="register-notice" role="status">Registration is not connected yet. Your preview remains only in this browser session.</p>}</> : <><span className="panel-label">Empty preview</span><p>Complete the form to see a local summary of your choices. No model will be created.</p></>}</div>
    </div>
  </div></section>;
}
