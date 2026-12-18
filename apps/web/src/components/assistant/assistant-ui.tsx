"use client";

import { useState } from "react";
import Link from "next/link";

type Message = { id: string; role: "user" | "assistant"; content: string };

function MessageText({ content }: { content: string }) {
  return <p className="assistant-message-text">{content}</p>;
}

export function AssistantLauncher() {
  const [open, setOpen] = useState(false);
  return <div className="assistant-launcher"><button type="button" className="app-button app-button-primary" aria-expanded={open} aria-controls="public-assistant" onClick={() => setOpen((value) => !value)}>Assistant</button>{open ? <div id="public-assistant" className="assistant-popover" role="dialog" aria-label="Public assistant"><h2>Assistant preview</h2><p className="app-muted">The support assistant is not connected yet. No message leaves this browser.</p><Link className="app-button" href="/login">Sign in for the workspace</Link><button type="button" className="app-button" onClick={() => setOpen(false)}>Close</button></div> : null}</div>;
}

export function AssistantWorkspace() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const send = async (event: React.FormEvent) => {
    event.preventDefault();
    const content = draft.trim();
    if (!content || busy) return;
    setMessages((items) => [...items, { id: crypto.randomUUID(), role: "user", content }]);
    setDraft(""); setBusy(true); setError("The assistant service is not configured yet. Your message was not sent.");
  };
  return <div className="app-stack"><div className="app-page-head"><div><span className="eyebrow">AI Assistant</span><h1>Workspace assistant</h1><p className="app-muted">Ask about your projects and documented workflow when the assistant is configured.</p></div><button type="button" className="app-button" onClick={() => { setMessages([]); setError(null); }}>Delete conversation</button></div>
    <div className="assistant-suggestions" aria-label="Suggested questions">{["What does my project need next?", "Explain the evaluation metrics", "Where are my retained datasets?"] .map((suggestion) => <button type="button" className="app-button" key={suggestion} onClick={() => setDraft(suggestion)}>{suggestion}</button>)}</div>
    <section className="app-panel assistant-thread" aria-live="polite"><h2>Conversation</h2>{!messages.length ? <div className="app-state">No messages yet. The assistant is pending configuration.</div> : messages.map((message) => <div className={`assistant-message assistant-message-${message.role}`} key={message.id}><strong>{message.role === "user" ? "You" : "Assistant"}</strong><MessageText content={message.content} /></div>)}{error ? <p role="alert" className="app-error">{error} <button type="button" onClick={() => setError(null)}>Dismiss</button></p> : null}</section>
    <form className="assistant-composer" onSubmit={send}><label htmlFor="assistant-message">Message</label><textarea id="assistant-message" value={draft} onChange={(event) => setDraft(event.target.value)} rows={4} maxLength={4000} placeholder="Ask a question…" disabled={busy} /><div className="app-actions"><button type="submit" className="app-button app-button-primary" disabled={!draft.trim() || busy}>Send</button>{busy ? <button type="button" className="app-button" onClick={() => setBusy(false)}>Stop</button> : null}<button type="button" className="app-button" onClick={() => setError("Retry is unavailable until the assistant service is configured.")} disabled={!error}>Retry</button></div></form>
  </div>;
}
