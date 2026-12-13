import { ArchitecturesSection, FaqSection, FeaturesSection, FinalCta, HomeHero, ShowcaseSection, WorkflowSection } from "@/components/home-sections";
import { GuestDemo } from "@/components/guest-demo";

export default function HomePage() {
  return <main id="main-content"><HomeHero /><FeaturesSection /><WorkflowSection /><ArchitecturesSection /><ShowcaseSection /><GuestDemo /><FaqSection /><FinalCta /></main>;
}
