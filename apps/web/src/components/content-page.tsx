import type { ReactNode } from "react";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";

type ContentPageProps = { title: string; intro: string; note?: string; children: ReactNode };

export function ContentPage({ title, intro, note, children }: ContentPageProps) {
  return <main id="main-content" className="content-page"><div className="container content-shell">
    <Link className="back-link" href="/#home"><ArrowLeft size={16} aria-hidden="true" /> Back to home</Link>
    <h1>{title}</h1><p className="content-intro">{intro}</p>{note && <p className="draft-banner" role="note">{note}</p>}
    <div className="content-body">{children}</div>
  </div></main>;
}
