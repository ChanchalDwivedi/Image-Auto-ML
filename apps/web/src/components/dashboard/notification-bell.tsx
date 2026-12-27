"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, Check, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import { notificationSoundEnabled, setNotificationSoundEnabled, unlockNotificationAudio } from "@/lib/notifications/sound";

type NotificationItem = { id: string; title: string; body: string; created_at: string; read_at: string | null; project_id?: string | null };
type NotificationSummary = { unread_count: number };
type NotificationResponse = { items: NotificationItem[] };

export function NotificationBell() {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [soundEnabled, setSoundEnabled] = useState(() => notificationSoundEnabled());
  const menuRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const query = useQuery({ queryKey: ["notifications", "summary"], queryFn: ({ signal }) => dashboardRequest<NotificationSummary>("notifications/summary", { signal }), retry: false, staleTime: 15_000 });
  const items = useQuery({ queryKey: ["notifications", "preview"], queryFn: ({ signal }) => dashboardRequest<NotificationResponse>("notifications?page=1&page_size=5", { signal }), enabled: open, retry: false });
  const count = query.data?.unread_count;
  const markAllMutation = useMutation({
    mutationFn: () => dashboardRequest("notifications/read-all", { method: "POST", body: {} }),
    onSuccess: async () => {
      await Promise.all([queryClient.invalidateQueries({ queryKey: ["notifications"] }), queryClient.invalidateQueries({ queryKey: ["notifications", "summary"] })]);
    },
  });
  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: PointerEvent) {
      if (event.target instanceof Node && !menuRef.current?.contains(event.target)) setOpen(false);
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") { setOpen(false); triggerRef.current?.focus(); }
    }
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => { document.removeEventListener("pointerdown", onPointerDown); document.removeEventListener("keydown", onKeyDown); };
  }, [open]);
  return <div className="notification-menu" ref={menuRef}>
    <button ref={triggerRef} type="button" aria-label={count ? `${count} unread notifications` : "Notifications"} aria-expanded={open} aria-controls="notification-popover" className="app-icon-link notification-trigger" onClick={() => setOpen((value) => !value)}><Bell size={19} />{typeof count === "number" && count > 0 ? <span className="notification-badge" aria-hidden="true">{count > 99 ? "99+" : count}</span> : null}</button>
    {open && <section id="notification-popover" className="notification-popover" aria-label="Notifications">
      <header><h2>Notifications</h2><label className="notification-quiet"><span>Notification sound</span><input type="checkbox" checked={soundEnabled} onChange={(event) => { setSoundEnabled(event.target.checked); setNotificationSoundEnabled(event.target.checked); if (event.target.checked) unlockNotificationAudio(); }} /><i aria-hidden="true" /></label><button className="notification-close" type="button" aria-label="Close notifications" onClick={() => setOpen(false)}><X size={17} /></button></header>
      {items.isPending ? <p className="notification-state" role="status">Loading notifications…</p> : items.isError ? <p className="notification-state" role="alert">Notifications could not be loaded.</p> : !items.data?.items.length ? <p className="notification-state">No notifications yet.</p> : <ul>{items.data.items.map((item) => <li className={item.read_at ? "" : "is-unread"} key={item.id}><span className="notification-unread-dot" aria-hidden="true" /><div><strong>{item.title}</strong><p>{item.body}</p><small>{new Date(item.created_at).toLocaleString()}</small>{item.project_id && <Link href={`/dashboard/projects#project-${encodeURIComponent(item.project_id)}`} onClick={() => setOpen(false)}>Open project</Link>}</div></li>)}</ul>}
      {markAllMutation.isError ? <p className="notification-action-error" role="alert">Could not update notifications. Try again.</p> : null}
      <footer><button type="button" onClick={() => markAllMutation.mutate()} disabled={!count || markAllMutation.isPending}>{markAllMutation.isPending ? "Updating…" : "Mark all as read"} <Check size={15} /></button><Link href="/dashboard/notifications" onClick={() => setOpen(false)}>View all</Link></footer>
    </section>}
  </div>;
}
