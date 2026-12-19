import { ArchitecturesSection, FaqSection, FeaturesSection, FinalCta, HomeHero, WorkflowSection } from "@/components/home-sections";
import { DemoVideoSection } from "@/components/demo-video-section";

export default function HomePage() {
  return <main id="main-content"><HomeHero /><FeaturesSection /><WorkflowSection /><ArchitecturesSection /><DemoVideoSection /><FaqSection /><FinalCta /></main>;
}
