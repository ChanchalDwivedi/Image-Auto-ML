import Link from "next/link";
import { displayDate, displayStatus } from "@/lib/dashboard/client-api";
import type { Project } from "@/lib/dashboard/types";

export function ProjectCard({ project }: { project: Project }) {
  return <article className="app-project-card"><div><h3><Link href={`/dashboard/projects/${project.id}`}>{project.name}</Link></h3><span className="app-status">{displayStatus(project.status)}</span></div>
    <p>{project.class_count} {project.class_count === 1 ? "class" : "classes"}</p>
    <p>Architectures: {project.architectures?.length ? project.architectures.join(", ") : "Not selected yet"}</p>
    <p>Updated {displayDate(project.updated_at)}</p>
    <p>Completed models: {project.completed_models ?? "Not tracked yet"}</p>
    {project.progress_percent === null ? <p>{project.status === "processing" ? "Progress total unavailable" : "No progress recorded"}</p> :
      <div><label htmlFor={`progress-${project.id}`}>Progress: {project.progress_percent}%</label><progress id={`progress-${project.id}`} value={project.progress_percent} max="100" /></div>}
  </article>;
}
