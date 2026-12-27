"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { AlertTriangle, Bell, Check, CircleX, Info, X } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import { playNotificationTone, unlockNotificationAudio } from "@/lib/notifications/sound";

type ToastNotice = { id: string; title: string; body: string; project_id: string | null; tone: "neutral" | "success" | "warning" | "error" };
type NotificationPage = { items: Array<{ id: string; title: string; body: string; project_id: string | null; created_at: string }> };

function toneFor(title: string): ToastNotice["tone"] {
  const lower = title.toLowerCase();
  if (lower.includes("fail") || lower.includes("error")) return "error";
  if (lower.includes("cancel")) return "warning";
  if (lower.includes("completed") || lower.includes("ready")) return "success";
  return "neutral";
}

export function NotificationToasts() {
  const [toasts, setToasts] = useState<ToastNotice[]>([]);
  const seen = useRef<Set<string> | null>(null);
  const query = useQuery({
    queryKey: ["notifications", "toast-monitor"],
    queryFn: ({ signal }) => dashboardRequest<NotificationPage>("notifications?page=1&page_size=20", { signal }),
    refetchInterval: 15_000,
    refetchIntervalInBackground: true,
    refetchOnWindowFocus: true,
    retry: false,
  });

  useEffect(() => {
    document.addEventListener("pointerdown", unlockNotificationAudio, { passive: true });
    document.addEventListener("keydown", unlockNotificationAudio);
    return () => {
      document.removeEventListener("pointerdown", unlockNotificationAudio);
      document.removeEventListener("keydown", unlockNotificationAudio);
    };
  }, []);

  useEffect(() => {
    if (!query.data) return;
    if (!seen.current) { seen.current = new Set(query.data.items.map((item) => item.id)); return; }
    const unseen = query.data.items.filter((item) => !seen.current?.has(item.id));
    for (const item of query.data.items) seen.current.add(item.id);
    if (unseen.length) {
      playNotificationTone();
      setToasts((current) => [...unseen.slice().reverse().map((item) => ({ ...item, tone: toneFor(item.title) })), ...current].slice(0, 4));
    }
  }, [query.data]);

  useEffect(() => {
    if (!toasts.length) return;
    const timer = window.setTimeout(() => setToasts((current) => current.slice(1)), 7000);
    return () => window.clearTimeout(timer);
  }, [toasts]);

  function dismiss(id: string) { setToasts((current) => current.filter((toast) => toast.id !== id)); }
  if (!toasts.length) return null;
  return <div className="app-toast-stack" aria-label="Project notifications" aria-live="polite" aria-relevant="additions">
    {toasts.map((toast) => {
      const Icon = toast.tone === "success" ? Check : toast.tone === "warning" ? AlertTriangle : toast.tone === "error" ? CircleX : toast.title.toLowerCase().includes("notification") ? Bell : Info;
      return <article className={`app-toast is-${toast.tone}`} role="status" key={toast.id}>
        <span className="app-toast-icon"><Icon size={20} aria-hidden="true" /></span>
        <div className="app-toast-copy"><strong>{toast.title}</strong><p>{toast.body}</p>{toast.project_id ? <Link href={`/dashboard/projects#project-${encodeURIComponent(toast.project_id)}`} onClick={() => dismiss(toast.id)}>Open project</Link> : null}</div>
        <button type="button" aria-label={`Dismiss ${toast.title}`} onClick={() => dismiss(toast.id)}><X size={19} /></button>
      </article>;
    })}
  </div>;
}
