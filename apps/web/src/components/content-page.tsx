import type { ReactNode } from "react";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { Illustration } from "@/components/illustration";

type ContentPageProps = { title: string; intro: string; note?: string; illustration?: string; children: ReactNode };

export function ContentPage({ title, intro, note, illustration, children }: ContentPageProps) {
  return <main id="main-content" className="content-page"><div className="container content-shell">
    <Link className="back-link" href="/#home"><ArrowLeft size={16} aria-hidden="true" /> Back to home</Link>
    <div className="content-heading"> <div><h1>{title}</h1><p className="content-intro">{intro}</p></div>{illustration ? <Illustration className="content-illustration" src={illustration} alt="" /> : null}</div>{note && <p className="draft-banner" role="note">{note}</p>}
    <div className="content-body">{children}</div>
  </div></main>;
}
