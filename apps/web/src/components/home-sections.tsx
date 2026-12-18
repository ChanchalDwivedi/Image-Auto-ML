import Link from "next/link";
import { Illustration } from "@/components/illustration";
import {
  ArrowRight, BookOpenText, BrainCircuit,
  ChartNoAxesCombined, CheckCheck, CircleHelp, Database, Download, FlaskConical,
  Images, ScanSearch,
  Sparkles, WandSparkles, type LucideIcon,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { HeroMedia } from "@/components/hero-media";
import { architectures, workflow } from "@/lib/site-data";

const features: { icon: LucideIcon; title: string; copy: string; illustration: string }[] = [
  { icon: BrainCircuit, title: "AI requirement analysis", copy: "Analyze class descriptions for ambiguity, overlap, and visual feasibility before collection.", illustration: "/illustrations/ai-analyzing-project.svg" },
  { icon: Images, title: "Image collection", copy: "Gather suitable images for each of your classes.", illustration: "/illustrations/collecting-images.svg" },
  { icon: ScanSearch, title: "Dataset validation and preparation", copy: "Check image quality, remove duplicates, balance classes, and create safe dataset splits.", illustration: "/illustrations/preparing-dataset.svg" },
  { icon: FlaskConical, title: "Automated model training", copy: "Train the selected architectures sequentially within measured resource limits.", illustration: "/illustrations/training-ai-model.svg" },
  { icon: ChartNoAxesCombined, title: "Model evaluation", copy: "Compare measured accuracy, F1, latency, and other results on held-out data.", illustration: "/illustrations/evaluating-ai-model.svg" },
  { icon: Download, title: "Model exports", copy: "Download a verified model package when your work is complete.", illustration: "/illustrations/download-ready.svg" },
];

const faqs = [
  { question: "Can I train a model on this site today?", answer: "Not yet. The public site provides a remote walkthrough video. It does not create a project, fetch images, or train a model." },
  { question: "Where would training images come from?", answer: "The planned product gathers suitable images from approved sources and keeps their usage details with the project. Availability and suitability are not guaranteed." },
  { question: "Do I need to choose all five architectures?", answer: "The planned product lets users select individual architectures, a recommendation, or all five. The remote walkthrough explains the planned selection flow." },
  { question: "Can I download or test a model?", answer: "Downloads and the prediction playground require completed, verified models. Neither is available in the current public-site slice." },
  { question: "Is the robot the AI chatbot?", answer: "No. The planned robot is a separate, deterministic site companion. The planned chatbot is a support interface with permission-limited answers." },
];

export function HomeHero() {
  return <section id="home" className="hero hero-video-section section-anchor">
    <div className="container"><HeroMedia text="CLASVIORA" /></div>
    <div className="container hero-video-actions"><p>The planned workflow analyzes your classes, collects eligible images, prepares data, trains selected models, and makes results easier to compare and export.</p><div className="hero-actions"><Button asChild><Link href="/#demo">Get Started <ArrowRight size={17} aria-hidden="true" /></Link></Button><Button asChild variant="outline"><Link href="/#demo">Watch the demo</Link></Button></div><p className="availability-note"><CheckCheck size={17} aria-hidden="true" /> Public preview only. Training and accounts are not connected yet.</p></div>
  </section>;
}

export function FeaturesSection() {
  return <section id="features" className="section section-anchor">
    <div className="container">
      <div className="section-heading"><div><h2>Features</h2><p>Everything you need to move from image ideas to usable model packages.</p></div></div>
      <div className="features-grid">{features.map(({ icon: Icon, title, copy, illustration }) => <article className="feature-card" key={title}><div className="feature-visual"><div className="feature-icon"><Icon size={23} strokeWidth={1.8} aria-hidden="true" /></div><Illustration src={illustration} alt="" width={640} height={480} /></div><h3>{title}</h3><span className="feature-rule" aria-hidden="true" /><p>{copy}</p></article>)}</div>
    </div>
  </section>;
}

export function WorkflowSection() {
  const icons: LucideIcon[] = [BookOpenText, WandSparkles, Images, ScanSearch, Database, FlaskConical, ChartNoAxesCombined, Sparkles, Download];
  return <section id="how-it-works" className="section section-anchor workflow-band"><div className="container">
    <div className="section-heading"><div><h2>How it works</h2><p>A clear path from class descriptions to a verified model package.</p></div></div>
    <div className="workflow-radial"><div className="workflow-radial-ring" aria-hidden="true" /><div className="workflow-radial-core"><span>Image AutoML</span><strong>How it<br />works</strong></div><ol className="workflow-sequence">{workflow.map(([title, copy], index) => { const Icon = icons[index]; return <li key={title} tabIndex={0}><span className="step-number">{index + 1}</span><Icon size={22} strokeWidth={1.8} aria-hidden="true" /><h3>{title}</h3><p className="workflow-tooltip" role="tooltip">{copy}</p></li>; })}</ol></div>
  </div></section>;
}

export function ArchitecturesSection() {
  return <section id="architectures" className="section section-anchor"><div className="container">
    <div className="section-heading"><div><h2>Five architectures to compare</h2><p>Planned support. Tradeoffs describe model families, not measured results for this platform.</p></div></div>
    <div className="architecture-grid">{architectures.map((item, index) => <article className="architecture-card" key={item.name}><div className="architecture-visual"><Illustration src={`/illustrations/Architectures/${["resnet50", "efficientnetv2-s", "mobilenetv3-large", "convnext-tiny", "advanced-visual-understanding"][index]}.svg`} alt="" width={640} height={480} /></div><div className="architecture-copy"><span className="architecture-label">Architecture</span><h3>{item.name}</h3><p>{item.note}</p><p className="architecture-fit">{item.fit}</p><div className="architecture-actions" aria-hidden="true"><span /><span /><span /></div></div></article>)}</div>
  </div></section>;
}

export function ShowcaseSection() {
  return <section id="showcase" className="section section-anchor showcase-band"><div className="container">
    <div className="section-heading"><div><h2>A look at the planned workspace</h2><p>Illustrative interface examples only. No project, training job, prediction, or measured result is shown.</p></div><span className="illustrative-tag">Illustrative, not live data</span></div>
    <div className="showcase-grid">
      <article className="showcase-panel showcase-wizard"><span className="panel-label">Illustrative wizard</span><h3>Describe the classes</h3><div className="mock-field"><span>Project name</span><strong>Leaf condition classifier</strong></div><div className="mock-field"><span>Class 1</span><strong>Healthy leaf</strong></div><div className="mock-field"><span>Class 2</span><strong>Diseased leaf</strong></div><p>No project was created.</p></article>
      <article className="showcase-panel"><span className="panel-label">Illustrative status</span><h3>See every stage</h3><ol className="mock-stage-list"><li><span /> Analyze descriptions</li><li><span /> Collect eligible images</li><li><span /> Prepare and train</li><li><span /> Evaluate and export</li></ol><p>No job is running; progress appears only when work is recorded.</p></article>
      <article className="showcase-panel"><span className="panel-label">Illustrative comparison</span><h3>Compare real results later</h3><div className="mock-table" role="table" aria-label="Illustrative comparison layout with no results"><div role="row"><span role="columnheader">Model</span><span role="columnheader">Macro F1</span><span role="columnheader">Latency</span></div><div role="row"><span role="cell">Selected model</span><span role="cell">No result</span><span role="cell">No result</span></div></div><p>Metrics will be shown only after evaluation.</p></article>
      <article className="showcase-panel"><span className="panel-label">Illustrative analytics and playground</span><h3>Understand and try a model</h3><div className="mock-playground"><div className="mock-image"><Images size={30} aria-hidden="true" /></div><div><strong>Image preview</strong><span>Prediction unavailable</span><span>Scores unavailable</span></div></div><p>Uploads and inference are not connected in this preview.</p></article>
    </div>
  </div></section>;
}

export function FaqSection() {
  return <section id="faq" className="section section-anchor"><div className="container faq-layout"><div><CircleHelp className="faq-icon" size={28} aria-hidden="true" /><h2>Frequently asked questions</h2><p>What the public preview does today, and what the blueprint plans next.</p></div><div className="faq-list">{faqs.map((item) => <details key={item.question}><summary>{item.question}</summary><p>{item.answer}</p></details>)}</div></div></section>;
}

export function FinalCta() {
  return <section className="section final-cta"><div className="container cta-inner"><div><h2>See the workflow in action.</h2><p>Watch the remote product demo while the full platform is being built.</p></div><Button variant="outline" asChild><Link href="/#demo">Watch the demo <ArrowRight size={17} aria-hidden="true" /></Link></Button></div></section>;
}
