import Link from "next/link";
import { ChartNoAxesCombined, CircleHelp, Cpu, FileClock, FolderKanban, Gauge, KeyRound, Settings2, Users, Workflow } from "lucide-react";
import AdminModuleView from "@/components/dashboard/admin-module-view";

const modules = [
  { slug: "", label: "Overview", icon: Gauge },
  { slug: "users", label: "User Management", icon: Users },
  { slug: "projects", label: "Project Management", icon: FolderKanban },
  { slug: "jobs", label: "Jobs & Queue", icon: Workflow },
  { slug: "resources", label: "Resource Monitoring", icon: Cpu },
  { slug: "providers", label: "API & Providers", icon: KeyRound },
  { slug: "analytics", label: "Model Analytics", icon: ChartNoAxesCombined },
  { slug: "feedback", label: "Feedback", icon: CircleHelp },
  { slug: "logs", label: "Logs & Audit", icon: FileClock },
  { slug: "settings", label: "System Settings", icon: Settings2 },
];

export function AdminPanelLayout({ children, active = "" }: { children: React.ReactNode; active?: string }) {
  return <section className="admin-panel" aria-label="Administration">
    <header className="admin-panel-heading"><div><span className="eyebrow">Platform administration</span><h1>Admin Panel</h1><p>Manage platform operations and review system health.</p></div></header>
    <div className="admin-panel-body">
      <nav className="admin-nav" aria-label="Admin modules">
        {modules.map(({ slug, label, icon: Icon }) => <Link key={label} href={`/dashboard/admin${slug ? `/${slug}` : ""}`} aria-current={active === slug ? "page" : undefined}><Icon size={17} aria-hidden="true" /><span>{label}</span></Link>)}
      </nav>
      <div className="admin-panel-content">{children}</div>
    </div>
  </section>;
}

export function AdminModulePage({ slug }: { slug: string }) {
  const adminModule = modules.find((item) => item.slug === slug);
  if (!adminModule || !slug) return null;
  return <AdminModuleView slug={slug} />;
}
