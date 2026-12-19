"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { MessageCircle, X, Plus, Mic, Sparkles } from "lucide-react";
import { usePathname } from "next/navigation";
import { Illustration } from "@/components/illustration";

type Message = { id: string; role: "user" | "assistant"; content: string };

function MessageText({ content }: { content: string }) {
  return <p className="assistant-message-text">{content}</p>;
}

export function AssistantLauncher() {
  const [open, setOpen] = useState(false);
  const pathname = usePathname();
  const protectedApp = pathname.startsWith("/dashboard");
  return <div className="assistant-launcher">
    {open ? <div id="site-assistant" className="assistant-popover" role="dialog" aria-label="CLASVIORA assistant" aria-modal="false">
      <div className="assistant-popover-heading"><div><span className="eyebrow">CLASVIORA</span><h2>How can I help you today?</h2></div><button type="button" className="assistant-close" onClick={() => setOpen(false)} aria-label="Close assistant"><X size={18} /></button></div>
      <p className="assistant-welcome-copy">{protectedApp ? "Ask about your workspace and project workflow." : "Explore the website and planned workflow."}</p>
      <div className="assistant-prompt-grid" aria-label="Suggested questions">{["Explain the workflow", "Compare architectures", "What should I do next?", "Show evaluation metrics"].map((prompt) => <button type="button" key={prompt} onClick={() => window.dispatchEvent(new CustomEvent("assistant:prompt", { detail: prompt }))}><Sparkles size={14} aria-hidden="true" />{prompt}</button>)}</div>
      <AssistantComposer compact />
      {!protectedApp ? <><p className="assistant-preview-note">This preview does not send messages anywhere.</p><Link className="assistant-signin-link" href="/login" onClick={() => setOpen(false)}>Sign in for workspace help</Link></> : null}
    </div> : null}
    <button type="button" className="assistant-fab" title={open ? "Close Chat" : "Open Chat"} aria-expanded={open} aria-controls="site-assistant" aria-label={open ? "Close AI chat" : "Open AI chat"} onClick={() => setOpen((value) => !value)}><MessageCircle size={23} aria-hidden="true" /></button>
  </div>;
}

function AssistantComposer({ compact = false }: { compact?: boolean }) {
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    const applyPrompt = (event: Event) => setDraft((event as CustomEvent<string>).detail);
    window.addEventListener("assistant:prompt", applyPrompt);
    return () => window.removeEventListener("assistant:prompt", applyPrompt);
  }, []);
  const send = (event: React.FormEvent) => {
    event.preventDefault();
    if (!draft.trim() || busy) return;
    setDraft(""); setBusy(true); setError("The assistant service is not configured yet. Your message was not sent.");
  };
  return <form className={`assistant-composer${compact ? " assistant-composer-compact" : ""}`} onSubmit={send}>
    <label htmlFor={compact ? "floating-assistant-message" : "assistant-message"}>Message</label>
    <div className="assistant-input-shell"><span className="assistant-input-icon" aria-hidden="true"><Plus size={18} /></span><textarea id={compact ? "floating-assistant-message" : "assistant-message"} value={draft} onChange={(event) => setDraft(event.target.value)} rows={compact ? 1 : 4} maxLength={4000} placeholder="Ask anything…" disabled={busy} /><span className="assistant-input-icon assistant-mic-icon" aria-hidden="true"><Mic size={17} /></span></div>
    <div className="app-actions"><button type="submit" className="app-button app-button-primary" disabled={!draft.trim() || busy}>Send</button>{busy ? <button type="button" className="app-button" onClick={() => setBusy(false)}>Stop</button> : null}{error ? <button type="button" className="app-button" onClick={() => setError(null)}>Dismiss</button> : null}</div>
    {error ? <p role="alert" className="app-error">{error}</p> : null}
  </form>;
}

export function AssistantWorkspace() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  return <div className="app-stack"><div className="app-page-head"><div><span className="eyebrow">AI Assistant</span><h1>Workspace assistant</h1><p className="app-muted">Ask about your projects and documented workflow when the assistant is configured.</p></div><button type="button" className="app-button" onClick={() => { setMessages([]); setError(null); }}>Delete conversation</button></div>
    <div className="assistant-suggestions" aria-label="Suggested questions">{["What does my project need next?", "Explain the evaluation metrics", "Where are my retained datasets?"] .map((suggestion) => <button type="button" className="app-button" key={suggestion} onClick={() => setDraft(suggestion)}>{suggestion}</button>)}</div>
    <section className="app-panel assistant-thread" aria-live="polite"><h2>Conversation</h2>{!messages.length ? <div className="app-state"><Illustration className="state-illustration state-illustration-small" src="/illustrations/no-conversations.svg" alt="" />No messages yet. The assistant is pending configuration.</div> : messages.map((message) => <div className={`assistant-message assistant-message-${message.role}`} key={message.id}><strong>{message.role === "user" ? "You" : "Assistant"}</strong><MessageText content={message.content} /></div>)}{error ? <p role="alert" className="app-error">{error} <button type="button" onClick={() => setError(null)}>Dismiss</button></p> : null}</section>
    <AssistantComposer />
  </div>;
}
