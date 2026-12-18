"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Bell } from "lucide-react";
import { dashboardRequest } from "@/lib/dashboard/client-api";

type NotificationSummary = { unread_count: number };

export function NotificationBell() {
  const query = useQuery({ queryKey: ["notifications", "summary"], queryFn: ({ signal }) => dashboardRequest<NotificationSummary>("notifications/summary", { signal }), retry: false, staleTime: 15_000 });
  const count = query.data?.unread_count;
  return <Link href="/dashboard/notifications" aria-label={count ? `${count} unread notifications` : "Notifications"} className="app-icon-link"><Bell size={19} />{typeof count === "number" && count > 0 ? <span className="notification-badge" aria-hidden="true">{count > 99 ? "99+" : count}</span> : null}</Link>;
}
