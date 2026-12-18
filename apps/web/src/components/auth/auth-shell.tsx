import Link from "next/link";
import type { ReactNode } from "react";
import { Illustration } from "@/components/illustration";

export function AuthShell({ title, intro, illustration, children }: { title: string; intro: string; illustration?: string; children: ReactNode }) {
  return <main id="main-content" className="auth-page">
    <div className="auth-card">
      <Link className="text-link" href="/">← Back to home</Link>
      {illustration ? <Illustration className="auth-illustration" src={illustration} alt="" /> : null}
      <h1>{title}</h1>
      <p className="auth-intro">{intro}</p>
      {children}
    </div>
  </main>;
}

export function AuthMessage({ children, error = false }: { children: ReactNode; error?: boolean }) {
  return <p className={error ? "auth-message auth-message-error" : "auth-message"} role={error ? "alert" : "status"}>{children}</p>;
}

export function AuthUnavailable() {
  return <AuthMessage error>Authentication is not configured on this site. Ask the owner to complete account setup.</AuthMessage>;
}
