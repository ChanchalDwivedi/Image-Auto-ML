"use client";

import { useEffect, useRef, useState } from "react";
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
  const [messages, setMessages] = useState<Message[]>([]);
  const pathname = usePathname();
  const protectedApp = pathname.startsWith("/dashboard");
  useEffect(() => {
    const receive = (event: Event) => {
      const detail = (event as CustomEvent<{ question?: string; answer?: string }>).detail;
      if (typeof detail.question !== "string" || typeof detail.answer !== "string") return;
      const stamp = Date.now();
      setMessages((current) => [...current,
        { id: `${stamp}-user`, role: "user", content: detail.question! },
        { id: `${stamp}-assistant`, role: "assistant", content: detail.answer! },
      ]);
    };
    window.addEventListener("assistant:answer", receive);
    return () => window.removeEventListener("assistant:answer", receive);
  }, []);
  return <div className="assistant-launcher">
    {open ? <div id="site-assistant" className="assistant-popover" role="dialog" aria-label="CLASVIORA assistant" aria-modal="false">
      <div className="assistant-popover-heading"><div><span className="eyebrow">CLASVIORA</span><h2>How can I help you today?</h2></div><button type="button" className="assistant-close" onClick={() => setOpen(false)} aria-label="Close assistant"><X size={18} /></button></div>
      <p className="assistant-welcome-copy">{protectedApp ? "Ask about your workspace and project workflow." : "Explore the website and planned workflow."}</p>
      <div className="assistant-prompt-grid" aria-label="Suggested questions">{["Explain the workflow", "Compare architectures", "What should I do next?", "Show evaluation metrics"].map((prompt) => <button type="button" key={prompt} onClick={() => window.dispatchEvent(new CustomEvent("assistant:prompt", { detail: prompt }))}><Sparkles size={14} aria-hidden="true" />{prompt}</button>)}</div>
      {messages.length ? <div className="assistant-thread" aria-live="polite">{messages.map((message) => <div className={`assistant-message assistant-message-${message.role}`} key={message.id}><strong>{message.role === "user" ? "You" : "Assistant"}</strong><MessageText content={message.content} /></div>)}</div> : null}
      <AssistantComposer compact />
      {!protectedApp ? <><p className="assistant-preview-note">This preview does not send messages anywhere.</p><Link className="assistant-signin-link" href="/login" onClick={() => setOpen(false)}>Sign in for workspace help</Link></> : null}
    </div> : null}
    <button type="button" className="assistant-fab" title={open ? "Close Chat" : "Open Chat"} aria-expanded={open} aria-controls="site-assistant" aria-label={open ? "Close AI chat" : "Open AI chat"} onClick={() => setOpen((value) => !value)}><MessageCircle size={23} aria-hidden="true" /></button>
  </div>;
}

function AssistantComposer({ compact = false, onSessionId }: { compact?: boolean; onSessionId?: (id: string) => void }) {
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const pathname = usePathname();
  const projectMatch = pathname.match(/^\/dashboard\/projects\/([0-9a-f-]{36})(?:\/|$)/i);
  useEffect(() => {
    const applyPrompt = (event: Event) => setDraft((event as CustomEvent<string>).detail);
    window.addEventListener("assistant:prompt", applyPrompt);
    return () => window.removeEventListener("assistant:prompt", applyPrompt);
  }, []);
  const send = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!draft.trim() || busy) return;
    const question = draft.trim();
    setDraft(""); setBusy(true); setError(null);
    window.dispatchEvent(new CustomEvent("viora:event", { detail: { name: "Assistant processing", priority: 4, durationMs: 0 } }));
    try {
      const response = await fetch("/dashboard/api/v1/assistant/messages", { method: "POST", headers: { "Content-Type": "application/json" }, credentials: "same-origin", cache: "no-store", body: JSON.stringify({ question, ...(sessionId ? { session_id: sessionId } : {}), ...(projectMatch ? { project_id: projectMatch[1] } : {}) }) });
      const payload = await response.json() as { detail?: string; answer?: string };
      if (!response.ok) throw new Error(payload.detail ?? "The assistant service is unavailable.");
      const returnedSession = (payload as { session_id?: string }).session_id;
      if (returnedSession) { setSessionId(returnedSession); onSessionId?.(returnedSession); sessionStorage.setItem("clasviora-assistant-session", returnedSession); }
      window.dispatchEvent(new CustomEvent("assistant:answer", { detail: { ...payload, question } }));
      window.dispatchEvent(new CustomEvent("viora:event", { detail: { name: "Assistant response", priority: 4, durationMs: 3200 } }));
    } catch (value) { setError(value instanceof Error ? value.message : "The assistant service is unavailable."); }
    finally { setBusy(false); }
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
  const [error, setError] = useState<string | null>(null);
  const [sessionId, setSessionId] = useState<string | null>(() => typeof window === "undefined" ? null : sessionStorage.getItem("clasviora-assistant-session"));
  const initialSessionId = useRef(sessionId);
  useEffect(() => {
    const saved = initialSessionId.current;
    if (!saved) return;
    fetch(`/dashboard/api/v1/assistant/sessions/${encodeURIComponent(saved)}`, { credentials: "same-origin", cache: "no-store" })
      .then(async (response) => response.ok ? await response.json() as { messages?: Message[] } : null)
      .then((payload) => { if (payload?.messages) setMessages(payload.messages.map((item, index) => ({ ...item, id: `${saved}-${index}` }))); })
      .catch(() => setError("Conversation history is unavailable."));
  }, []);
  useEffect(() => {
    const receive = (event: Event) => {
      const detail = (event as CustomEvent<{ question?: string; answer?: string; session_id?: string }>).detail;
      if (typeof detail.question !== "string" || typeof detail.answer !== "string") return;
      const question = detail.question;
      const answer = detail.answer;
      setMessages((current) => [...current,
        { id: `${Date.now()}-user`, role: "user", content: question },
        { id: `${Date.now()}-assistant`, role: "assistant", content: answer },
      ]);
    };
    window.addEventListener("assistant:answer", receive);
    return () => window.removeEventListener("assistant:answer", receive);
  }, []);
  const deleteConversation = async () => {
    if (!sessionId) { setMessages([]); setError(null); return; }
    const response = await fetch(`/dashboard/api/v1/assistant/sessions/${encodeURIComponent(sessionId)}`, { method: "DELETE", headers: { "Content-Type": "application/json" }, credentials: "same-origin", cache: "no-store" });
    if (!response.ok) { setError("The conversation could not be deleted."); return; }
    setMessages([]); setSessionId(null); sessionStorage.removeItem("clasviora-assistant-session"); setError(null);
  };
  return <div className="app-stack"><div className="app-page-head"><div><span className="eyebrow">AI Assistant</span><h1>Workspace assistant</h1><p className="app-muted">Ask about your projects and documented workflow when the assistant is configured.</p></div><button type="button" className="app-button" onClick={() => void deleteConversation()}>Delete conversation</button></div>
    <div className="assistant-suggestions" aria-label="Suggested questions">{["What does my project need next?", "Explain the evaluation metrics", "Where are my retained datasets?"] .map((suggestion) => <button type="button" className="app-button" key={suggestion} onClick={() => window.dispatchEvent(new CustomEvent("assistant:prompt", { detail: suggestion }))}>{suggestion}</button>)}</div>
    <section className="app-panel assistant-thread" aria-live="polite"><h2>Conversation</h2>{!messages.length ? <div className="app-state"><Illustration className="state-illustration state-illustration-small" src="/illustrations/no-conversations.svg" alt="" />No messages yet. Ask a question to begin.</div> : messages.map((message) => <div className={`assistant-message assistant-message-${message.role}`} key={message.id}><strong>{message.role === "user" ? "You" : "Assistant"}</strong><MessageText content={message.content} /></div>)}{error ? <p role="alert" className="app-error">{error} <button type="button" onClick={() => setError(null)}>Dismiss</button></p> : null}</section>
    <AssistantComposer onSessionId={setSessionId} />
  </div>;
}
