import { ArchitecturesSection, FaqSection, FeaturesSection, HomeHero, WorkflowSection } from "@/components/home-sections";
import { GuestDemo } from "@/components/guest-demo";

export default function HomePage() {
  return <main id="main-content"><HomeHero /><FeaturesSection /><WorkflowSection /><ArchitecturesSection /><GuestDemo /><FaqSection /></main>;
}
