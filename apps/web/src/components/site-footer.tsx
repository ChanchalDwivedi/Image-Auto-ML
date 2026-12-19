import Link from "next/link";
import { BrandLogo } from "@/components/brand-logo";

export function SiteFooter() {
  return <footer className="site-footer">
    <div className="container footer-grid">
      <div className="footer-brand">
        <Link className="brand footer-brand-logo" href="/#home"><BrandLogo tagline /></Link>
        <p>Build image classification intelligence without writing machine learning code.</p>
      </div>
      <nav aria-label="Product links"><h2>Product</h2><Link href="/#features">Features</Link><Link href="/#how-it-works">How It Works</Link><Link href="/#architectures">Architectures</Link><Link href="/dashboard">Projects</Link></nav>
      <nav aria-label="Resource links"><h2>Resources</h2><Link href="/docs">Documentation</Link><Link href="/#faq">FAQ</Link><Link href="/contact">Contact Us</Link><Link href="/dashboard/help">Help &amp; Support</Link></nav>
      <nav aria-label="Legal links"><h2>Legal</h2><Link href="/privacy">Privacy Policy</Link><Link href="/terms">Terms of Service</Link><Link href="/cookies">Cookie Policy</Link></nav>
    </div>
    <div className="container footer-bottom"><span>© {new Date().getFullYear()} CLASVIORA AI. All rights reserved.</span></div>
  </footer>;
}
