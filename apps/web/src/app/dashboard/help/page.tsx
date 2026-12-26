"use client";

import Link from "next/link";
import { BookOpen, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { faqs } from "@/lib/site-data";

export default function HelpPage() {
  const [search, setSearch] = useState("");
  const filteredFaqs = useMemo(() => {
    const term = search.trim().toLocaleLowerCase();
    return term ? faqs.filter(([question, answer]) => `${question} ${answer}`.toLocaleLowerCase().includes(term)) : faqs;
  }, [search]);

  return <div className="help-page app-stack">
    <header className="help-page-hero">
      <span className="eyebrow">Help &amp; Support</span>
      <h1>How can we help?</h1>
      <label className="help-search">
        <Search size={18} aria-hidden="true" />
        <span className="sr-only">Search frequently asked questions</span>
        <input type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search frequently asked questions" />
      </label>
    </header>

    <section className="help-resource-grid" aria-label="Support resources">
      <Link className="help-resource-card" href="/dashboard/user-manual">
        <span className="help-resource-icon"><BookOpen size={21} aria-hidden="true" /></span>
        <span className="help-resource-copy"><strong>User Manual</strong><small>Open the User Manual</small></span>
        <span className="help-resource-action">View manual</span>
      </Link>
    </section>

    <section className="help-faq-section" aria-labelledby="help-faq-heading">
      <div className="help-faq-heading"><h2 id="help-faq-heading">Frequently asked questions</h2></div>
      <div className="faq-list">{filteredFaqs.length ? filteredFaqs.map(([question, answer]) => <details key={question} name="dashboard-faq"><summary>{question}</summary><p>{answer}</p></details>) : <p className="help-faq-empty">No questions match your search.</p>}</div>
    </section>
  </div>;
}
