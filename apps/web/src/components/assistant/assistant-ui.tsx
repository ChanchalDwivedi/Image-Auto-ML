"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { History, MessageCircle, Plus, Send, Sparkles, Trash2, X } from "lucide-react";
import { usePathname } from "next/navigation";

type Message = { id: string; role: "user" | "assistant"; content: string; navigation?: string | null };
type SessionSummary = { id: string; preview: string; created_at: string; expires_at: string };
const SESSION_STORAGE_KEY = "clasviora-assistant-session";
const INTERNAL_PATH = /^\/(?:dashboard(?:\/|$)|(?:login|register|forgot-password|reset-password)(?:\/|$)|#)/;

function InternalLink({ href, children }: { href: string; children: string }) {
  return INTERNAL_PATH.test(href) ? <Link className="assistant-message-link" href={href}>{children}</Link> : null;
}

export function AssistantLauncher() {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [loadingOlder, setLoadingOlder] = useState(false);
  const [sessionHasMore, setSessionHasMore] = useState(false);
  const [historyError, setHistoryError] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const pathname = usePathname();
  const protectedApp = pathname.startsWith("/dashboard");
  const messagesEnd = useRef<HTMLDivElement>(null);

  async function loadSession(id: string) {
    const response = await fetch(`/dashboard/api/v1/assistant/sessions/${encodeURIComponent(id)}?limit=40&offset=0`, { credentials: "same-origin", cache: "no-store" });
    if (!response.ok) throw new Error("history-unavailable");
    const payload = await response.json() as { messages?: Array<{ role: string; content: string }>; has_more?: boolean };
    const restored = (payload.messages ?? []).filter((item): item is { role: "user" | "assistant"; content: string } =>
      (item.role === "user" || item.role === "assistant") && typeof item.content === "string");
    setMessages(restored.map((item, index) => ({ id: `${id}-${index}`, role: item.role, content: item.content })));
    setSessionHasMore(Boolean(payload.has_more));
    setSessionId(id);
    sessionStorage.setItem(SESSION_STORAGE_KEY, id);
  }

  useEffect(() => {
    if (!open || !protectedApp) return;
    let cancelled = false;
    (async () => {
      try {
        await Promise.resolve();
        if (cancelled) return;
        setLoadingHistory(true);
        setHistoryError(false);
        const saved = sessionStorage.getItem(SESSION_STORAGE_KEY);
        try {
          const response = await fetch("/dashboard/api/v1/assistant/sessions?limit=10", { credentials: "same-origin", cache: "no-store" });
          if (!response.ok) throw new Error("history-unavailable");
          const payload = await response.json() as { sessions?: SessionSummary[] };
          if (cancelled) return;
          const available = Array.isArray(payload.sessions) ? payload.sessions : [];
          setSessions(available);
          const selected = available.find((item) => item.id === saved) ?? available[0];
          if (selected) await loadSession(selected.id);
          else { setSessionId(null); setMessages([]); sessionStorage.removeItem(SESSION_STORAGE_KEY); }
        } catch {
          if (!saved) throw new Error("history-unavailable");
          await loadSession(saved);
        }
      } catch {
        if (!cancelled) setHistoryError(true);
      } finally {
        if (!cancelled) setLoadingHistory(false);
      }
    })();
    return () => { cancelled = true; };
  }, [open, protectedApp]);

  useEffect(() => { messagesEnd.current?.scrollIntoView({ block: "end", behavior: "smooth" }); }, [messages]);

  function startNewChat() {
    setSessionId(null);
    setMessages([]);
    setSessionHasMore(false);
    setHistoryError(false);
    setConfirmDelete(false);
    sessionStorage.removeItem(SESSION_STORAGE_KEY);
  }

  async function selectSession(id: string) {
    setLoadingHistory(true);
    try { await loadSession(id); setHistoryError(false); }
    catch { setHistoryError(true); }
    finally { setLoadingHistory(false); }
  }

  async function loadOlderMessages() {
    if (!sessionId || loadingOlder || !sessionHasMore) return;
    setLoadingOlder(true);
    try {
      const offset = messages.length;
      const response = await fetch(`/dashboard/api/v1/assistant/sessions/${encodeURIComponent(sessionId)}?limit=40&offset=${offset}`, { credentials: "same-origin", cache: "no-store" });
      if (!response.ok) throw new Error("history-unavailable");
      const payload = await response.json() as { messages?: Array<{ role: string; content: string }>; has_more?: boolean };
      const older = (payload.messages ?? []).filter((item): item is { role: "user" | "assistant"; content: string } =>
        (item.role === "user" || item.role === "assistant") && typeof item.content === "string");
      setMessages((current) => [...older.map((item, index) => ({ id: `${sessionId}-${offset}-${index}`, ...item })), ...current]);
      setSessionHasMore(Boolean(payload.has_more));
      setHistoryError(false);
    } catch { setHistoryError(true); }
    finally { setLoadingOlder(false); }
  }

  async function deleteCurrentSession() {
    if (!sessionId) { startNewChat(); return; }
    try {
      const response = await fetch(`/dashboard/api/v1/assistant/sessions/${encodeURIComponent(sessionId)}`, {
        method: "DELETE", credentials: "same-origin", cache: "no-store",
        headers: { "Content-Type": "application/json" },
      });
      if (!response.ok) throw new Error("delete-unavailable");
      setSessions((current) => current.filter((item) => item.id !== sessionId));
      startNewChat();
    } catch { setHistoryError(true); }
    finally { setConfirmDelete(false); }
  }

  function receiveAnswer(question: string, payload: { answer?: string; navigation?: string | null; session_id?: string | null }) {
    const stamp = Date.now();
    setMessages((current) => [...current,
      { id: `${stamp}-user`, role: "user", content: question },
      { id: `${stamp}-assistant`, role: "assistant", content: payload.answer ?? "I couldn’t answer that right now. Please try again." , navigation: payload.navigation },
    ]);
    if (payload.session_id) {
      setHistoryError(false);
      setSessionId(payload.session_id);
      sessionStorage.setItem(SESSION_STORAGE_KEY, payload.session_id);
      setSessions((current) => current.some((item) => item.id === payload.session_id) ? current : [
        { id: payload.session_id, preview: question.slice(0, 120), created_at: new Date().toISOString(), expires_at: "" }, ...current,
      ] as SessionSummary[]);
    }
  }

  return <div className="assistant-launcher">
    {open ? <section id="site-assistant" className="assistant-popover" role="dialog" aria-label="CLASVIORA assistant" aria-modal="false">
      <header className="assistant-popover-heading">
        <div className="assistant-brand-mark" aria-hidden="true"><Sparkles size={18} /></div>
        <div className="assistant-heading-copy"><strong>CLASVIORA AI</strong><span>{protectedApp ? "Workspace assistant" : "Your AI assistant"}</span></div>
        {protectedApp ? <>
          <button type="button" className="assistant-header-action" onClick={startNewChat} title="New conversation" aria-label="Start a new conversation"><Plus size={17} /></button>
          <details className="assistant-history-menu"><summary aria-label="Conversation history" title="Conversation history"><History size={17} /></summary>
            <div className="assistant-history-list"><strong>Recent conversations</strong>
              {sessions.length ? sessions.map((item) => <button type="button" key={item.id} onClick={() => void selectSession(item.id)}>{item.preview || "Conversation"}</button>) : <span>No saved conversations yet.</span>}
            </div>
          </details>
          {sessionId ? <button type="button" className="assistant-header-action" onClick={() => setConfirmDelete(true)} title="Delete conversation" aria-label="Delete conversation"><Trash2 size={16} /></button> : null}
        </> : null}
        <button type="button" className="assistant-close" onClick={() => setOpen(false)} aria-label="Close assistant"><X size={18} /></button>
      </header>
      <div className="assistant-popover-body">
        {loadingHistory ? <p className="assistant-status" role="status">Loading your conversation…</p> : null}
        {historyError ? <p className="assistant-status" role="status">Conversation history is temporarily unavailable.</p> : null}
        {confirmDelete ? <div className="assistant-confirm" role="alertdialog" aria-label="Delete conversation">
          <p>Delete this conversation?</p><div><button type="button" onClick={() => setConfirmDelete(false)}>Cancel</button><button type="button" onClick={() => void deleteCurrentSession()}>Delete</button></div>
        </div> : null}
        {!messages.length && !loadingHistory ? <div className="assistant-welcome"><span className="eyebrow">AI SUPPORT</span><h2>How can I help you <span>today?</span></h2><p>{protectedApp ? "Ask about your workspace and project workflow." : "Explore the website and image classification workflow."}</p></div> : null}
        {messages.length ? <div className="assistant-thread" aria-live="polite">{messages.map((message) => <div className={`assistant-message assistant-message-${message.role}`} key={message.id}>
          <strong>{message.role === "user" ? "You" : "Assistant"}</strong><p className="assistant-message-text">{message.content}</p>
          {message.navigation ? <InternalLink href={message.navigation}>Open this page</InternalLink> : null}
        </div>)}{sessionHasMore ? <button type="button" className="assistant-load-older" onClick={() => void loadOlderMessages()} disabled={loadingOlder}>{loadingOlder ? "Loading earlier messages…" : "Load earlier messages"}</button> : null}<div ref={messagesEnd} /></div> : null}
      </div>
      {protectedApp ? <AssistantComposer sessionId={sessionId} onAnswer={receiveAnswer} /> : <div className="assistant-public-signin"><p>Sign in to ask the assistant about your workspace.</p><Link className="app-button app-button-primary" href="/login" onClick={() => setOpen(false)}>Sign in</Link></div>}
    </section> : null}
    <button type="button" className="assistant-fab" title={open ? "Close Chat" : "Open Chat"} aria-expanded={open} aria-controls="site-assistant" aria-label={open ? "Close AI chat" : "Open AI chat"} onClick={() => setOpen((value) => !value)}><MessageCircle size={23} aria-hidden="true" /></button>
  </div>;
}

function AssistantComposer({ sessionId, onAnswer }: { sessionId: string | null; onAnswer: (question: string, payload: { answer?: string; navigation?: string | null; session_id?: string | null }) => void }) {
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const activeRequest = useRef<AbortController | null>(null);
  const pathname = usePathname();
  const projectMatch = pathname.match(/^\/dashboard\/projects\/([0-9a-f-]{36})(?:\/|$)/i);
  useEffect(() => () => activeRequest.current?.abort(), []);

  async function send(event: FormEvent) {
    event.preventDefault();
    if (!draft.trim() || busy) return;
    const question = draft.trim();
    const controller = new AbortController();
    activeRequest.current = controller;
    setBusy(true); setError(null);
    window.dispatchEvent(new CustomEvent("viora:event", { detail: { name: "Assistant processing", priority: 4, durationMs: 0 } }));
    try {
      const response = await fetch("/dashboard/api/v1/assistant/messages", {
        method: "POST", headers: { "Content-Type": "application/json" }, credentials: "same-origin", cache: "no-store", signal: controller.signal,
        body: JSON.stringify({ question, ...(sessionId ? { session_id: sessionId } : {}), ...(projectMatch ? { project_id: projectMatch[1] } : {}) }),
      });
      const payload = await response.json() as { answer?: string; session_id?: string; navigation?: string | null };
      if (!response.ok) throw new Error("The assistant can’t respond right now. Please try again shortly.");
      setDraft("");
      onAnswer(question, payload);
      window.dispatchEvent(new CustomEvent("viora:event", { detail: { name: "Assistant response", priority: 4, durationMs: 3200 } }));
    } catch (caught) {
      if (caught instanceof DOMException && caught.name === "AbortError") return;
      setError("The assistant can’t respond right now. Please try again shortly.");
    } finally {
      if (activeRequest.current === controller) activeRequest.current = null;
      setBusy(false);
    }
  }

  return <form className="assistant-composer assistant-composer-compact" onSubmit={send}>
    <label htmlFor="floating-assistant-message">Message</label>
    <div className="assistant-input-shell"><span className="assistant-input-icon" aria-hidden="true"><Plus size={18} /></span>
      <textarea id="floating-assistant-message" value={draft} onChange={(event) => setDraft(event.target.value)} rows={1} maxLength={1000} placeholder="Ask anything…" disabled={busy} />
      {busy ? <button type="button" className="assistant-send-button" onClick={() => activeRequest.current?.abort()} aria-label="Stop waiting"><X size={17} /></button> : <button type="submit" className="assistant-send-button" disabled={!draft.trim()} aria-label="Send message"><Send size={17} /></button>}
    </div>
    {error ? <p role="alert" className="assistant-inline-error">{error}</p> : null}
  </form>;
}
