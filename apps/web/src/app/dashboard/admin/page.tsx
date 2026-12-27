import AdminOverview from "@/components/dashboard/admin-overview";
import { AdminPanelLayout } from "@/components/dashboard/admin-panel";

export default async function AdminPage() {
  return <AdminPanelLayout active=""><AdminOverview /></AdminPanelLayout>;
}
