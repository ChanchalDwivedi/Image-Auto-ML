import Link from "next/link";
import type { ReactNode } from "react";
import { Illustration } from "@/components/illustration";

export function AuthShell({ title, intro, illustration, children, variant = "split" }: { title: string; intro: string; illustration?: string; children: ReactNode; variant?: "split" | "compact" }) {
  const compact = variant === "compact";
  return <main id="main-content" className={`auth-page${compact ? " auth-page-compact" : ""}`}>
    <div className={`auth-card${compact ? " auth-card-compact" : ""}`}>
      {compact ? <>
        <div className="auth-compact-icon" aria-hidden="true">⌁</div>
        <h1>{title}</h1><p className="auth-intro">{intro}</p>
        <div className="auth-compact-content">{children}</div>
        <Link className="auth-compact-back" href="/login">Back to login</Link>
      </> : <>
        <section className="auth-art-panel"><Link className="auth-back-link" href="/">← Back to home</Link>
          {illustration ? <Illustration className="auth-illustration" src={illustration} alt="" /> : null}
          <p className="auth-art-caption">Ideas into intelligence.<br /><span>Build your next image classifier.</span></p>
        </section>
        <section className="auth-main-panel"><div className="auth-form-inner">
          <Link className="auth-mobile-back" href="/">← Back to home</Link>
          <h1>{title}</h1><p className="auth-intro">{intro}</p>{children}
        </div></section>
      </>}
    </div>
  </main>;
}

export function AuthMessage({ children, error = false }: { children: ReactNode; error?: boolean }) {
  return <p className={error ? "auth-message auth-message-error" : "auth-message"} role={error ? "alert" : "status"}>{children}</p>;
}

export function AuthUnavailable() {
  return <AuthMessage error>Authentication is not configured on this site. Ask the owner to complete account setup.</AuthMessage>;
}
