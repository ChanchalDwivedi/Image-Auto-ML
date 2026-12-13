import Link from "next/link";
import { Layers3 } from "lucide-react";

export function SiteFooter() {
  return <footer className="site-footer">
    <div className="container footer-inner">
      <div>
        <Link className="brand" href="/#home"><span className="brand-mark"><Layers3 size={19} aria-hidden="true" /></span> Image AutoML</Link>
        <p>Automated image classification is planned. This public site and guest demo do not run training.</p>
      </div>
      <nav aria-label="Footer navigation">
        <Link href="/about">About</Link><Link href="/contact">Contact</Link><Link href="/docs">Docs</Link>
        <Link href="/privacy">Privacy draft</Link><Link href="/terms">Terms draft</Link><Link href="/cookies">Cookies draft</Link>
      </nav>
    </div>
  </footer>;
}
