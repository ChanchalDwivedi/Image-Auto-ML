import { NotificationsList } from "@/components/dashboard/notifications-list";

export default function NotificationsPage() {
  return <div className="app-stack"><div><span className="eyebrow">Updates</span><h1>Notifications</h1><p className="app-muted">Processing and account updates appear here when delivery is configured.</p></div><NotificationsList /></div>;
}
