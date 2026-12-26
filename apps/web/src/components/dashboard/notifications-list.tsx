"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import { enableBrowserPush } from "@/lib/notifications/push";
import { Illustration } from "@/components/illustration";
import Link from "next/link";

type NotificationItem = { id: string; title: string; body: string; created_at: string; read_at: string | null; project_id?: string | null };
type NotificationResponse = { items: NotificationItem[] };

export function NotificationsList() {
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ["notifications"], queryFn: ({ signal }) => dashboardRequest<NotificationResponse>("notifications", { signal }), retry: false });
  const mutation = useMutation({
    mutationFn: async ({ id }: { id?: string }) => id
      ? dashboardRequest(`notifications/${encodeURIComponent(id)}/read`, { method: "PATCH", body: {} })
      : dashboardRequest("notifications/read-all", { method: "POST", body: {} }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["notifications"] });
      await queryClient.invalidateQueries({ queryKey: ["notifications", "summary"] });
    },
  });
  const pushMutation = useMutation({ mutationFn: enableBrowserPush });
  if (query.isPending) return <div className="app-state" role="status">Loading notifications…</div>;
  if (query.isError) return <div className="app-state" role="alert">Notifications are not connected yet. Delivery and history will appear here after the service is configured.</div>;
  if (!query.data?.items.length) return <div className="app-state" role="status"><Illustration className="state-illustration state-illustration-small" src="/illustrations/no-notifications.svg" alt="" />No notifications yet.</div>;
  return <><div className="app-actions"><button type="button" className="app-button" onClick={() => mutation.mutate({})} disabled={mutation.isPending}>{mutation.isPending ? "Updating…" : "Mark all read"}</button><button type="button" className="app-button" onClick={() => pushMutation.mutate()} disabled={pushMutation.isPending}>{pushMutation.isPending ? "Enabling…" : "Enable browser notifications"}</button></div>{mutation.isError ? <p role="alert" className="app-error">Could not update notifications. Try again.</p> : null}{pushMutation.isError ? <p role="alert" className="app-error">Browser notifications could not be enabled.</p> : null}{pushMutation.data === "enabled" ? <p role="status">Browser notifications enabled.</p> : null}<ul className="app-notification-list">{query.data.items.map((item) => <li key={item.id} className={item.read_at ? "" : "is-unread"}><div><strong>{item.title}</strong><p>{item.body}</p><small>{new Date(item.created_at).toLocaleString()}</small>{item.project_id ? <Link href={`/dashboard/projects#project-${encodeURIComponent(item.project_id)}`}>Open project</Link> : null}{!item.read_at ? <button type="button" className="app-button" onClick={() => mutation.mutate({ id: item.id })} disabled={mutation.isPending}>{mutation.isPending ? "Updating…" : "Mark read"}</button> : null}</div></li>)}</ul></>;
}
