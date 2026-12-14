import Link from "next/link";

export default function NewProjectPage() {
  return <div className="app-stack"><div><span className="eyebrow">Create Project</span><h1>Project creation is pending</h1><p className="app-muted">The project wizard and training submission are not connected yet. No project will be created from this page.</p></div><div className="app-panel"><Link href="/dashboard/projects">Return to My Projects</Link></div></div>;
}
