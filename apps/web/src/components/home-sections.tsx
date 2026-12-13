import Link from "next/link";
import {
  Activity, ArrowDown, ArrowRight, BookOpenText, BrainCircuit,
  ChartNoAxesCombined, CheckCheck, CircleHelp, Database, Download, FlaskConical,
  Images, Layers3, LockKeyhole, MessageSquareText, ScanSearch, Smartphone,
  Sparkles, WandSparkles, type LucideIcon,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { HeroMedia } from "@/components/hero-media";
import { architectures, workflow } from "@/lib/site-data";

const features: { icon: LucideIcon; title: string; copy: string }[] = [
  { icon: BrainCircuit, title: "Gemini analysis", copy: "Planned checks for ambiguous, overlapping, or hard-to-see class descriptions before collection." },
  { icon: Images, title: "Licensed collection", copy: "Planned image sourcing from Wikimedia Commons and Openverse with provenance and conservative license checks." },
  { icon: ScanSearch, title: "Validation and ETL", copy: "Planned corruption, duplicate, and relevance checks before balancing and leakage-aware splitting." },
  { icon: FlaskConical, title: "Model training", copy: "Planned sequential transfer learning for the architectures you select, within measured resource limits." },
  { icon: ChartNoAxesCombined, title: "Comparison and analytics", copy: "Planned model metrics and charts from the same held-out test images, with limitations shown." },
  { icon: Download, title: "Verified exports", copy: "Planned PyTorch and ONNX packages, with conversion formats shown only when verified." },
  { icon: Activity, title: "Playground and feedback", copy: "Planned image predictions, score context, and optional feedback after models exist." },
  { icon: MessageSquareText, title: "Assistant and robot", copy: "A separate AI support assistant and deterministic roaming robot are later-stage work." },
  { icon: Smartphone, title: "PWA and notifications", copy: "Online-first installation and useful job notices are planned, subject to device support." },
  { icon: LockKeyhole, title: "Privacy controls", copy: "Private artifacts, ownership checks, and defined retention are part of the planned platform." },
];

const faqs = [
  { question: "Can I train a model on this site today?", answer: "Not yet. The current guest demo previews inputs in your browser only. It does not create a project, fetch images, call Gemini, or train a model." },
  { question: "Where would training images come from?", answer: "The planned pipeline searches Wikimedia Commons and Openverse, checks eligible licenses and source details, and records attribution. Availability and suitability are not guaranteed." },
  { question: "Do I need to choose all five architectures?", answer: "The planned product lets users select individual architectures, a recommendation, or all five. The guest demo only previews a selection." },
  { question: "Can I download or test a model?", answer: "Downloads and the prediction playground require completed, verified models. Neither is available in the current public-site slice." },
  { question: "Is the robot the AI chatbot?", answer: "No. The planned robot is a separate, deterministic site companion. The planned chatbot is a support interface with permission-limited answers." },
];

export function HomeHero() {
  return <section id="home" className="hero section-anchor">
    <div className="container hero-grid">
      <div className="hero-copy">
        <h1>From a few descriptions to an image classifier.</h1>
        <p className="hero-lede">The planned Image AutoML workflow will analyze your classes, collect eligible images, prepare data, train selected models, and make results easier to compare and export.</p>
        <div className="hero-actions">
          <Button asChild><Link href="/#demo">Get Started <ArrowRight size={17} aria-hidden="true" /></Link></Button>
          <Button asChild variant="outline"><Link href="/#demo">Try the guest demo</Link></Button>
        </div>
        <p className="availability-note"><CheckCheck size={17} aria-hidden="true" /> Public preview only. Training and accounts are not connected yet.</p>
        <a className="scroll-cue" href="#features">Explore the planned workflow <ArrowDown size={15} aria-hidden="true" /></a>
      </div>
      <HeroMedia />
    </div>
  </section>;
}

export function FeaturesSection() {
  return <section id="features" className="section section-anchor">
    <div className="container">
      <div className="section-heading"><div><h2>Everything in one clear workflow</h2><p>These capabilities are planned. The public preview currently offers only the guest input demo.</p></div></div>
      <div className="features-grid">{features.map(({ icon: Icon, title, copy }) => <article className="feature-card" key={title}><div className="feature-icon"><Icon size={23} strokeWidth={1.8} aria-hidden="true" /></div><h3>{title}</h3><p>{copy}</p></article>)}</div>
    </div>
  </section>;
}

export function WorkflowSection() {
  const icons: LucideIcon[] = [BookOpenText, WandSparkles, Images, ScanSearch, Database, FlaskConical, ChartNoAxesCombined, Sparkles, Download];
  return <section id="how-it-works" className="section section-anchor workflow-band"><div className="container">
    <div className="section-heading"><div><h2>How it works: nine steps</h2><p>A proposed path from class descriptions to a verified model package.</p></div></div>
    <ol className="workflow-list">{workflow.map(([title, copy], index) => { const Icon = icons[index]; return <li key={title}><span className="step-number">{index + 1}</span><Icon size={24} strokeWidth={1.8} aria-hidden="true" /><h3>{title}</h3><p>{copy}</p></li>; })}</ol>
  </div></section>;
}

export function ArchitecturesSection() {
  return <section id="architectures" className="section section-anchor"><div className="container">
    <div className="section-heading"><div><h2>Five architectures to compare</h2><p>Planned support. Tradeoffs describe model families, not measured results for this platform.</p></div></div>
    <div className="architecture-grid">{architectures.map((item) => <article className="architecture-card" key={item.name}><div className="architecture-icon"><Layers3 size={22} aria-hidden="true" /></div><h3>{item.name}</h3><p>{item.note}</p><p className="architecture-fit">{item.fit}</p></article>)}</div>
  </div></section>;
}

export function ShowcaseSection() {
  return <section id="showcase" className="section section-anchor showcase-band"><div className="container">
    <div className="section-heading"><div><h2>A look at the planned workspace</h2><p>Illustrative interface examples only. No project, training job, prediction, or measured result is shown.</p></div><span className="illustrative-tag">Illustrative, not live data</span></div>
    <div className="showcase-grid">
      <article className="showcase-panel showcase-wizard"><span className="panel-label">Illustrative wizard</span><h3>Describe the classes</h3><div className="mock-field"><span>Project name</span><strong>Leaf condition classifier</strong></div><div className="mock-field"><span>Class 1</span><strong>Healthy leaf</strong></div><div className="mock-field"><span>Class 2</span><strong>Diseased leaf</strong></div><p>No project was created.</p></article>
      <article className="showcase-panel"><span className="panel-label">Illustrative status</span><h3>See every stage</h3><ol className="mock-stage-list"><li><span /> Analyze descriptions</li><li><span /> Collect eligible images</li><li><span /> Prepare and train</li><li><span /> Evaluate and export</li></ol><p>No job is running; progress appears only when the backend reports it.</p></article>
      <article className="showcase-panel"><span className="panel-label">Illustrative comparison</span><h3>Compare real results later</h3><div className="mock-table" role="table" aria-label="Illustrative comparison layout with no results"><div role="row"><span role="columnheader">Model</span><span role="columnheader">Macro F1</span><span role="columnheader">Latency</span></div><div role="row"><span role="cell">Selected model</span><span role="cell">No result</span><span role="cell">No result</span></div></div><p>Metrics will be shown only after evaluation.</p></article>
      <article className="showcase-panel"><span className="panel-label">Illustrative analytics and playground</span><h3>Understand and try a model</h3><div className="mock-playground"><div className="mock-image"><Images size={30} aria-hidden="true" /></div><div><strong>Image preview</strong><span>Prediction unavailable</span><span>Scores unavailable</span></div></div><p>Uploads and inference are not connected in this preview.</p></article>
    </div>
  </div></section>;
}

export function FaqSection() {
  return <section id="faq" className="section section-anchor"><div className="container faq-layout"><div><CircleHelp className="faq-icon" size={28} aria-hidden="true" /><h2>Frequently asked questions</h2><p>What the public preview does today, and what the blueprint plans next.</p></div><div className="faq-list">{faqs.map((item) => <details key={item.question}><summary>{item.question}</summary><p>{item.answer}</p></details>)}</div></div></section>;
}

export function FinalCta() {
  return <section className="section final-cta"><div className="container cta-inner"><div><h2>Start with a clear description.</h2><p>Try the browser-only guest demo while the full platform is being built.</p></div><Button variant="outline" asChild><Link href="/#demo">Try the guest demo <ArrowRight size={17} aria-hidden="true" /></Link></Button></div></section>;
}
