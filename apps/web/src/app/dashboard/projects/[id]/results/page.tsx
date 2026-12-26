"use client";

import Link from "next/link";
import { use, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Illustration } from "@/components/illustration";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import { ARCHITECTURES } from "@/lib/wizard/validation";

type Evaluation = { id: string; status: string; models: Array<{ model: string; status: string; score: number | null; accuracy: number | null }> };

export default function ProjectResultsPage({ params, searchParams }: { params: Promise<{ id: string }>; searchParams: Promise<{ architecture?: string }> }) {
  const { id } = use(params);
  const { architecture: preferredArchitecture } = use(searchParams);
  const router = useRouter();
  const redirected = useRef(false);
  const [waitAttempt, setWaitAttempt] = useState(0);
  const [expiredAttempt, setExpiredAttempt] = useState<string | null>(null);
  const attemptId = `${id}:${waitAttempt}`;
  const waitExpired = expiredAttempt === attemptId;
  const query = useQuery({
    queryKey: ["project-results", id],
    queryFn: ({ signal }) => dashboardRequest<Evaluation>(`projects/${encodeURIComponent(id)}/evaluation/latest`, { signal }),
    retry: 1,
    refetchOnMount: "always",
    refetchOnWindowFocus: true,
    refetchInterval: (current) => current.state.data?.models.some((item) => item.status === "evaluated") || waitExpired ? false : 2000,
  });
  const model = useMemo(() => {
    const available = (query.data?.models ?? []).filter((item) => item.status === "evaluated");
    const preferredName = ARCHITECTURES.find((item) => item.id === preferredArchitecture)?.api;
    return (preferredName ? available.find((item) => item.model === preferredName) : undefined)
      ?? [...available].sort((left, right) => (right.score ?? -1) - (left.score ?? -1) || (right.accuracy ?? -1) - (left.accuracy ?? -1))[0];
  }, [preferredArchitecture, query.data]);
  const hasModel = Boolean(model);

  useEffect(() => {
    if (hasModel) return;
    const timeout = window.setTimeout(() => setExpiredAttempt(attemptId), 60000);
    return () => window.clearTimeout(timeout);
  }, [attemptId, hasModel]);

  useEffect(() => {
    if (redirected.current || !model || !query.data) return;
    const routeArchitecture = ARCHITECTURES.find((item) => item.api === model.model)?.id;
    if (!routeArchitecture) return;
    redirected.current = true;
    router.replace(`/dashboard/projects/${encodeURIComponent(id)}/models/${encodeURIComponent(routeArchitecture)}/${encodeURIComponent(query.data.id)}`);
  }, [id, model, query.data, router]);

  if (model) return <div className="app-state" role="status"><Illustration className="state-illustration state-illustration-small" src="/illustrations/evaluating-ai-model.svg" alt="" />Opening your model dashboard…</div>;
  if (!waitExpired && (query.isPending || query.data || query.isError)) {
    return <div className="app-state" role="status">{query.isError ? "The model result is taking longer to load. Checking again…" : "Waiting for the completed model evaluation…"}</div>;
  }
  if (waitExpired) return <div className="app-state" role="alert"><Illustration className="state-illustration state-illustration-small" src="/illustrations/no-trained-models.svg" alt="" /><div><h1>Model results aren’t available yet</h1><p>The completed processing job has not returned an evaluated model. You can retry the lookup or review processing status.</p></div><div className="app-actions"><button className="app-button" type="button" onClick={() => { setWaitAttempt((current) => current + 1); void query.refetch(); }}>Try again</button><Link className="app-button" href="/dashboard/projects">My Projects</Link></div></div>;
  return null;
}
