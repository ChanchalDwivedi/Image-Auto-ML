"use client";

import { use } from "react";
import Link from "next/link";
import { Illustration } from "@/components/illustration";
import { useQuery } from "@tanstack/react-query";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import ModelDetailPanel from "@/components/dashboard/model-detail/model-detail-panel";
import type { ModelDetailData } from "@/components/dashboard/model-detail/types";

export default function ModelDetailPage({ params }: { params: Promise<{ id: string; architecture: string; runId: string }> }) {
  const { id, architecture, runId } = use(params);
  const query = useQuery({ queryKey: ["model-detail", id, architecture, runId], queryFn: ({ signal }) => dashboardRequest<ModelDetailData>(`projects/${encodeURIComponent(id)}/models/${encodeURIComponent(architecture)}/${encodeURIComponent(runId)}`, { signal }), retry: 1 });
  return <div className="app-stack"><nav aria-label="Breadcrumb"><Link href="/dashboard/projects">My Projects</Link> <span aria-hidden="true">/</span> <Link href={`/dashboard/projects/${encodeURIComponent(id)}`}>Project</Link> <span aria-hidden="true">/</span> <span>{architecture}</span></nav>{query.isPending ? <div className="app-state" role="status"><Illustration className="state-illustration state-illustration-small" src="/illustrations/evaluating-ai-model.svg" alt="" />Loading model details…</div> : query.isError ? <div className="app-state" role="alert"><Illustration className="state-illustration state-illustration-small" src="/illustrations/model-expired.svg" alt="" />Model details are unavailable. <button type="button" onClick={() => query.refetch()}>Retry</button></div> : query.data ? <ModelDetailPanel data={query.data} /> : <div className="app-state"><Illustration className="state-illustration state-illustration-small" src="/illustrations/no-trained-models.svg" alt="" />No model details are available.</div>}</div>;
}
