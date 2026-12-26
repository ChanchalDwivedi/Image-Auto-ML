import { redirect } from "next/navigation";

export default async function ProjectShortcut({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  redirect(`/dashboard/projects#project-${encodeURIComponent(id)}`);
}
