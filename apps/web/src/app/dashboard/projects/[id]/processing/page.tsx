"use client";

import Link from "next/link";
import { use, useCallback } from "react";
import { useRouter } from "next/navigation";
import ProcessingPanel from "@/components/dashboard/processing-panel";

export default function ProcessingPage({ params, searchParams }: { params: Promise<{ id: string }>; searchParams: Promise<{ architecture?: string }> }) {
  const { id } = use(params);
  const { architecture: preferredArchitecture } = use(searchParams);
  const router = useRouter();

  const openModelDashboard = useCallback(() => {
    router.replace(`/dashboard/projects/${encodeURIComponent(id)}/results${preferredArchitecture ? `?architecture=${encodeURIComponent(preferredArchitecture)}` : ""}`);
  }, [id, preferredArchitecture, router]);

  return <div className="app-stack">
    <div className="app-page-head"><div><h1>Project progress</h1></div><Link href="/dashboard/projects">Go to My Projects</Link></div>
    <ProcessingPanel id={id} projectStatus="queued" onComplete={openModelDashboard} />
  </div>;
}
