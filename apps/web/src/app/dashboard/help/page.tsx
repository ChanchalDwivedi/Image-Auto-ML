import Link from "next/link";

export default function HelpPage() {
  return <div className="app-stack"><div><span className="eyebrow">Help & Support</span><h1>Help & Support</h1><p className="app-muted">Find current product information and the public contact form.</p></div>
    <section className="app-panel"><h2>Resources</h2><ul><li><Link href="/docs">Documentation</Link> — distinguishes available and planned features.</li><li><Link href="/#faq">Frequently asked questions</Link></li><li><Link href="/contact">Contact</Link> — delivery is not configured yet.</li></ul></section></div>;
}
