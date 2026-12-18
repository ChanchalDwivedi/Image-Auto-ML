import Link from "next/link";
import Image from "next/image";

export function SiteFooter() {
  return <footer className="site-footer">
    <div className="container footer-grid">
      <div className="footer-brand">
        <Link className="brand" href="/#home"><span className="brand-mark"><Image src="/brand/standalone-symbol.svg" alt="" width={24} height={24} /></span> Image AutoML</Link>
        <p className="footer-tagline">Build Intelligence. Not Code.</p>
        <p>Making image classification accessible through intelligent automation and no-code machine learning.</p>
      </div>
      <nav aria-label="Product links"><h2>Product</h2><Link href="/#features">Features</Link><Link href="/#how-it-works">How It Works</Link><Link href="/#architectures">Architectures</Link><Link href="/dashboard">Projects</Link></nav>
      <nav aria-label="Resource links"><h2>Resources</h2><Link href="/docs">Documentation</Link><Link href="/#faq">FAQ</Link><Link href="/contact">Contact Us</Link><Link href="/dashboard/help">Help &amp; Support</Link></nav>
      <nav aria-label="Legal links"><h2>Legal</h2><Link href="/privacy">Privacy Policy</Link><Link href="/terms">Terms of Service</Link><Link href="/cookies">Cookie Policy</Link></nav>
    </div>
    <div className="container footer-bottom"><span>© {new Date().getFullYear()} Image AutoML. All rights reserved.</span></div>
  </footer>;
}
