"use client";

import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, CheckCheck, CircleAlert, CircleCheck, CircleSlash2, Clock3, Inbox, Settings2, Trash2 } from "lucide-react";
import Link from "next/link";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import { enableBrowserPush } from "@/lib/notifications/push";

type NotificationItem = { id: string; kind: string; title: string; body: string; created_at: string; read_at: string | null; project_id?: string | null };
type NotificationResponse = { items: NotificationItem[]; total: number; unread_count: number; completed_count: number; attention_count: number };
type Filter = "all" | "unread" | "completed" | "issues";

function notificationType(item: NotificationItem): "completed" | "issue" | "update" {
  const title = item.title.toLowerCase();
  if (["failed", "error", "attention", "cancelled", "canceled"].some((term) => title.includes(term))) return "issue";
  if (["completed", "finished", "ready"].some((term) => title.includes(term))) return "completed";
  return "update";
}

function typeLabel(item: NotificationItem): string {
  const title = item.title.toLowerCase();
  if (title.includes("cancel")) return "Cancelled";
  if (notificationType(item) === "issue") return "Action required";
  if (notificationType(item) === "completed") return "Completed";
  return "Update";
}

function dateHeading(date: Date): string {
  const today = new Date();
  const sameDay = date.getFullYear() === today.getFullYear() && date.getMonth() === today.getMonth() && date.getDate() === today.getDate();
  const label = date.toLocaleDateString(undefined, { month: "long", day: "numeric" });
  return sameDay ? `Today, ${label}` : date.toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" });
}

export function NotificationsList() {
  const queryClient = useQueryClient();
  const [filter, setFilter] = useState<Filter>("all");
  const query = useQuery({ queryKey: ["notifications"], queryFn: ({ signal }) => dashboardRequest<NotificationResponse>("notifications?page=1&page_size=50", { signal }), retry: false });
  const markMutation = useMutation({
    mutationFn: async ({ id }: { id?: string }) => id
      ? dashboardRequest(`notifications/${encodeURIComponent(id)}/read`, { method: "PATCH", body: {} })
      : dashboardRequest("notifications/read-all", { method: "POST", body: {} }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["notifications"] });
      await queryClient.invalidateQueries({ queryKey: ["notifications", "summary"] });
    },
  });
  const pushMutation = useMutation({ mutationFn: enableBrowserPush });
  const clearMutation = useMutation({
    mutationFn: () => dashboardRequest<{ deleted: number }>("notifications", { method: "DELETE" }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["notifications"] });
      await queryClient.invalidateQueries({ queryKey: ["notifications", "summary"] });
    },
  });
  const visibleItems = useMemo(() => (query.data?.items ?? []).filter((item) => {
    if (filter === "unread") return !item.read_at;
    if (filter === "completed") return notificationType(item) === "completed";
    if (filter === "issues") return notificationType(item) === "issue";
    return true;
  }), [filter, query.data?.items]);
  const groups = useMemo(() => {
    const map = new Map<string, { label: string; items: NotificationItem[] }>();
    for (const item of visibleItems) {
      const date = new Date(item.created_at);
      const key = Number.isNaN(date.getTime()) ? "unknown" : `${date.getFullYear()}-${date.getMonth()}-${date.getDate()}`;
      if (!map.has(key)) map.set(key, { label: Number.isNaN(date.getTime()) ? "Date unavailable" : dateHeading(date), items: [] });
      map.get(key)?.items.push(item);
    }
    return [...map.values()];
  }, [visibleItems]);

  const summary = query.data;
  return <section className="notifications-page" aria-labelledby="notifications-title">
    <header className="notifications-page-head">
      <div className="notifications-page-title">
        <span className="notifications-page-icon"><Bell size={23} aria-hidden="true" /></span>
        <div><h1 id="notifications-title">Notifications</h1><p>Stay up to date with your projects.</p></div>
      </div>
      <Link className="notifications-settings" href="/dashboard/settings" aria-label="Notification settings"><Settings2 size={19} aria-hidden="true" /></Link>
    </header>

    <div className="notifications-summary" aria-label="Notification summary">
      <article className="notifications-summary-card"><span className="notifications-summary-icon"><Inbox size={16} aria-hidden="true" /></span><strong>{query.isPending ? "—" : summary?.total ?? 0}</strong><span>Total updates</span></article>
      <article className="notifications-summary-card is-completed"><span className="notifications-summary-icon"><CircleCheck size={16} aria-hidden="true" /></span><strong>{query.isPending ? "—" : summary?.completed_count ?? 0}</strong><span>Completed</span></article>
      <article className="notifications-summary-card is-attention"><span className="notifications-summary-icon"><CircleAlert size={16} aria-hidden="true" /></span><strong>{query.isPending ? "—" : summary?.attention_count ?? 0}</strong><span>Needs attention</span></article>
    </div>

    <div className="notifications-toolbar">
      <button type="button" className="notifications-mark-all" onClick={() => markMutation.mutate({})} disabled={query.isPending || !summary?.unread_count || markMutation.isPending}>
        <CheckCheck size={15} aria-hidden="true" />{markMutation.isPending ? "Updating…" : "Mark all read"}
      </button>
      <button type="button" className="notifications-clear" onClick={() => { if (window.confirm("Clear all notifications? This cannot be undone.")) clearMutation.mutate(); }} disabled={query.isPending || !summary?.total || clearMutation.isPending}>
        <Trash2 size={15} aria-hidden="true" />{clearMutation.isPending ? "Clearing…" : "Clear all"}
      </button>
    </div>

    {markMutation.isError ? <p className="notifications-feedback" role="alert">Could not update notifications. Try again.</p> : null}
    {clearMutation.isError ? <p className="notifications-feedback" role="alert">Could not clear notifications. Try again.</p> : null}
    {query.isError ? <div className="notifications-empty" role="alert"><CircleAlert size={22} aria-hidden="true" /><p>Notifications are unavailable right now.</p><button type="button" onClick={() => void query.refetch()}>Try again</button></div> : null}

    <div className="notifications-filters" role="group" aria-label="Filter notifications">
      {([ ["all", "All"], ["unread", "Unread"], ["completed", "Completed"], ["issues", "Issues"] ] as const).map(([value, label]) =>
        <button key={value} type="button" aria-pressed={filter === value} onClick={() => setFilter(value)}>{label}{value === "unread" && summary?.unread_count ? <span>{summary.unread_count}</span> : null}</button>
      )}
    </div>

    {query.isPending ? <div className="notifications-loading" role="status"><span className="notifications-spinner" />Loading notifications…</div> : null}
    {!query.isPending && !query.isError && visibleItems.length === 0 ? <div className="notifications-empty" role="status"><Inbox size={23} aria-hidden="true" /><p>{summary?.total ? "No notifications match this filter." : "No notifications yet."}</p>{!summary?.total ? <button type="button" onClick={() => pushMutation.mutate()} disabled={pushMutation.isPending}>{pushMutation.isPending ? "Enabling…" : "Enable browser notifications"}</button> : null}</div> : null}
    {pushMutation.isError ? <p className="notifications-feedback" role="alert">Browser notifications could not be enabled.</p> : null}
    {pushMutation.data === "enabled" ? <p className="notifications-feedback" role="status">Browser notifications enabled.</p> : null}

    {!query.isPending && !query.isError && visibleItems.length > 0 ? <div className="notifications-groups">
      {groups.map((group) => <section className="notifications-group" key={group.label} aria-label={group.label}>
        <header><h2>{group.label}</h2><span>{group.items.length} {group.items.length === 1 ? "update" : "updates"}</span></header>
        <ul>{group.items.map((item) => {
          const type = notificationType(item);
          const Icon = type === "completed" ? CircleCheck : type === "issue" ? (item.title.toLowerCase().includes("cancel") ? CircleSlash2 : CircleAlert) : Bell;
          return <li key={item.id} className={`notification-card is-${type}${item.read_at ? " is-read" : " is-unread"}`}>
            {!item.read_at ? <span className="notification-card-dot" aria-label="Unread" /> : null}
            <span className="notification-card-icon"><Icon size={18} aria-hidden="true" /></span>
            <div className="notification-card-content">
              <span className="notification-card-type">{typeLabel(item)}</span>
              <h3>{item.title}</h3><p>{item.body}</p>
              <div className="notification-card-meta"><span><Clock3 size={13} aria-hidden="true" />{new Date(item.created_at).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })}</span>
                <div>{item.project_id ? <Link href={`/dashboard/projects#project-${encodeURIComponent(item.project_id)}`}>Open project <span aria-hidden="true">↗</span></Link> : null}
                  {!item.read_at ? <button type="button" onClick={() => markMutation.mutate({ id: item.id })} disabled={markMutation.isPending}>Mark read</button> : null}</div>
              </div>
            </div>
          </li>;
        })}</ul>
      </section>)}
    </div> : null}
    {query.data && query.data.total > query.data.items.length ? <p className="notifications-page-note">Showing the latest {query.data.items.length} of {query.data.total} updates.</p> : null}
  </section>;
}
