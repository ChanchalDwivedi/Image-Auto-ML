import Link from "next/link";
import { ArrowRight, BrainCircuit, ChartNoAxesCombined, Download, FlaskConical, Images, Sparkles, WandSparkles, type LucideIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Illustration } from "@/components/illustration";
import { HeroMedia } from "@/components/hero-media";
import { architectures, workflow } from "@/lib/site-data";

const features: { icon: LucideIcon; title: string; copy: string; illustration: string }[] = [
  { icon: BrainCircuit, title: "Intelligent Project Creation", copy: "Turn your ideas into AI-ready projects. Simply define what you want to classify and let intelligent automation handle the complexity.", illustration: "/illustrations/ai-analyzing-project.svg" },
  { icon: Images, title: "Automated Dataset Preparation", copy: "From finding relevant images to cleaning and organizing them, your dataset is prepared automatically.", illustration: "/illustrations/preparing-dataset.svg" },
  { icon: FlaskConical, title: "Powerful Model Training", copy: "Train multiple AI models without writing code and follow your project's progress in real time.", illustration: "/illustrations/training-ai-model.svg" },
  { icon: ChartNoAxesCombined, title: "Smart Comparison & Analytics", copy: "Discover your best-performing model through intuitive comparisons, interactive insights and detailed reports.", illustration: "/illustrations/evaluating-ai-model.svg" },
  { icon: Download, title: "Test, Download & Integrate", copy: "Test your models with new images, explore predictions and download trained models for your own applications.", illustration: "/illustrations/download-ready.svg" },
  { icon: WandSparkles, title: "Intelligent Assistance", copy: "Get helpful guidance from the AI assistant and enjoy an interactive experience with VIORA, your digital companion.", illustration: "/illustrations/ai-analyzing-project.svg" },
];

const faqs = [
  ["What is CLASVIORA AI?", "CLASVIORA AI is a no-code image classification platform designed to help you turn class descriptions into trained, downloadable models."],
  ["Do I need coding or machine learning knowledge?", "No. The planned workflow is designed for people who want to build image classifiers without writing machine learning code."],
  ["Do I need to provide my own dataset?", "The planned workflow collects and prepares eligible images from approved sources. Dataset availability and suitability are not guaranteed."],
  ["Can I train multiple models?", "Yes. You can select individual architectures, recommended models or all five supported architectures for comparison."],
  ["How long does model training take?", "Training time depends on the project, dataset and available resources. CLASVIORA AI will show recorded progress when training is connected; it does not promise a fixed duration."],
  ["Can I download and use trained models?", "The planned product provides verified model packages when an export is available. The current public preview does not create downloadable models."],
  ["Can I test a model before downloading?", "The planned prediction playground lets you test completed models. The current public preview does not run inference."],
  ["How is my data protected?", "The product is designed around private project artifacts, ownership checks and retention controls. Final enforcement and provider configuration still require verification before launch."],
  ["Can I use CLASVIORA AI on mobile devices?", "The responsive web application is designed for mobile browsers, with installable PWA behavior varying by browser and device."],
  ["Who is VIORA?", "VIORA is CLASVIORA's deterministic digital robot companion. VIORA is separate from the AI support assistant and does not fabricate processing progress."],
] as const;

export function HomeHero() {
  return <section id="home" className="hero hero-video-section section-anchor"><div className="container"><HeroMedia /></div><div className="container hero-video-actions"><div><p className="hero-eyebrow">AI-Powered Image Classification</p><h1>Build Intelligence. Not Code.</h1><p>Turn your ideas into powerful image classification models without writing a single line of machine learning code. Let AI collect, prepare, train, evaluate and compare models — all in one intelligent platform.</p><div className="hero-actions"><Button asChild><Link href="/register">Get Started <ArrowRight size={17} aria-hidden="true" /></Link></Button><Button asChild variant="outline"><Link href="#demo">Watch Demo</Link></Button></div><p className="hero-supporting">No-Code <span aria-hidden="true">•</span> Automated Datasets <span aria-hidden="true">•</span> 5 Model Architectures</p></div></div></section>;
}

export function FeaturesSection() {
  return <section id="features" className="section section-anchor"><div className="container"><div className="section-heading"><div><p className="section-eyebrow">POWERFUL FEATURES</p><h2>Powerful AI. Effortlessly Simple.</h2><p>Everything you need to create, train and use intelligent image classification models — without the complexity.</p></div></div><div className="features-grid">{features.map(({ icon: Icon, title, copy, illustration }) => <article className="feature-card" key={title}><div className="feature-visual"><div className="feature-icon"><Icon size={23} strokeWidth={1.8} aria-hidden="true" /></div><Illustration src={illustration} alt="" width={640} height={480} /></div><h3>{title}</h3><span className="feature-rule" aria-hidden="true" /><p>{copy}</p></article>)}</div></div></section>;
}

export function WorkflowSection() {
  return <section id="how-it-works" className="section section-anchor workflow-band"><div className="container"><div className="section-heading"><div><p className="section-eyebrow">HOW IT WORKS</p><h2>From Idea to Intelligence.</h2><p>Five simple steps. No coding. No machine learning expertise required.</p></div></div><ol className="workflow-list">{workflow.map(([title, copy], index) => <li key={title} tabIndex={0}><span className="step-number">{index + 1}</span><Sparkles size={22} strokeWidth={1.8} aria-hidden="true" /><h3>{title}</h3><p>{copy}</p></li>)}</ol><div className="workflow-cta"><h3>Your Idea. Our Intelligence.</h3><p>Start building your own AI model today.</p><Button asChild><Link href="/register">Create Your First Project <ArrowRight size={17} aria-hidden="true" /></Link></Button></div></div></section>;
}

export function ArchitecturesSection() {
  const artwork = ["resnet50", "efficientnetv2-s", "mobilenetv3-large", "convnext-tiny", "advanced-visual-understanding"];
  return <section id="architectures" className="section section-anchor"><div className="container"><div className="section-heading"><div><p className="section-eyebrow">SUPPORTED ARCHITECTURES</p><h2>Five Powerful Models. Endless Possibilities.</h2><p>Choose from five advanced AI architectures, each offering different strengths in performance, speed and efficiency.</p></div></div><div className="architecture-grid">{architectures.map((item, index) => <article className="architecture-card" key={item.name}><div className="architecture-visual"><Illustration src={`/illustrations/Architectures/${artwork[index]}.svg`} alt="" width={640} height={480} /></div><div className="architecture-copy"><h3>{item.name === "ViT-B/16" ? "Vision Transformer (ViT-B/16)" : item.name} <span>— {index === 0 ? "Reliable & Versatile" : index === 1 ? "Balanced & Efficient" : index === 2 ? "Fast & Lightweight" : index === 3 ? "Modern & Powerful" : "Advanced Visual Understanding"}</span></h3><p>{item.note}</p><p className="architecture-fit">{item.fit}</p></div></article>)}</div><div className="architecture-cta"><div><h3>Not sure which model to choose?</h3><p>Let intelligent recommendations guide you towards the most suitable architectures for your project.</p></div><Button asChild><Link href="/register">Create Your Project <ArrowRight size={17} aria-hidden="true" /></Link></Button></div></div></section>;
}

export function FaqSection() {
  return <section id="faq" className="section section-anchor"><div className="container faq-layout"><div><p className="section-eyebrow">FREQUENTLY ASKED QUESTIONS</p><h2>Curious About CLASVIORA AI?</h2><p>Everything you need to know before building your first AI model.</p></div><div className="faq-list">{faqs.map(([question, answer]) => <details key={question} name="clasviora-faq"><summary>{question}</summary><p>{answer}</p></details>)}<p className="faq-contact">Still have questions? <Link href="/contact">We&apos;re here to help.</Link></p></div></div></section>;
}

export function FinalCta() {
  return <section className="section final-cta"><div className="container cta-inner"><div><h2>Build Intelligence. Not Code.</h2><p>Start creating your first image classification project.</p></div><Button asChild><Link href="/register">Get Started <ArrowRight size={17} aria-hidden="true" /></Link></Button></div></section>;
}
