import { dashboardRequest } from "@/lib/dashboard/client-api";
import { toApiArchitectures, type ArchitectureApiId, type WizardClass, type WizardInputs } from "./validation";

export type DraftResponse = {
  id: string;
  name: string;
  status: "draft";
  revision: number;
  input_version: number;
  architectures: ArchitectureApiId[];
  classes: Array<WizardClass & { id: string }>;
  analysis: AnalysisEnvelope | null;
};

export type AnalysisIssue = {
  kind: string;
  severity: "warning" | "blocking";
  class_indices: number[];
  message: string;
  suggestion: string;
};

export type AnalysisEnvelope = {
  id: string;
  input_version: number;
  fingerprint: string;
  model: string;
  result: {
    feasibility: "green" | "orange" | "red";
    summary: string;
    single_label_feasible: boolean;
    classes: Array<{
      class_index: number;
      normalized_label: string;
      visual_criteria: string[];
      search_queries: string[];
      negative_queries: string[];
      acquisition_difficulty: string;
      complexity: string;
      target_images_min: number;
      target_images_max: number;
    }>;
    issues: AnalysisIssue[];
    recommendations: Array<{ architecture: ArchitectureApiId; reason: string }>;
  };
  confirmed_at: string | null;
};

function projectPath(id: string): string {
  // The browser must never interpolate an arbitrary path into the authenticated proxy.
  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id)) {
    throw new Error("Invalid project identifier.");
  }
  return `/projects/${id}`;
}

export function createDraft(inputs: WizardInputs): Promise<DraftResponse> {
  return dashboardRequest<DraftResponse>("/projects", {
    method: "POST",
    body: { name: inputs.name, classes: inputs.classes },
  });
}

export function updateDraft(
  id: string,
  revision: number,
  changes: Partial<Pick<WizardInputs, "name" | "classes" | "selected_architectures">>,
): Promise<DraftResponse> {
  return dashboardRequest<DraftResponse>(projectPath(id), {
    method: "PATCH",
    body: {
      expected_revision: revision,
      ...changes,
      ...(changes.selected_architectures ? { selected_architectures: toApiArchitectures(changes.selected_architectures) } : {}),
    },
  });
}

export function getDraft(id: string): Promise<DraftResponse> {
  return dashboardRequest<DraftResponse>(`${projectPath(id)}/draft`);
}

export function analyzeDraft(id: string): Promise<AnalysisEnvelope> {
  return dashboardRequest<AnalysisEnvelope>(`${projectPath(id)}/analyze`, {
    method: "POST",
    body: {},
  });
}

export function confirmAnalysis(id: string): Promise<AnalysisEnvelope> {
  return dashboardRequest<AnalysisEnvelope>(`${projectPath(id)}/analysis/confirm`, {
    method: "POST",
    body: {},
  });
}

export function wizardError(error: unknown): string {
  if (error instanceof Error) {
    const status = "status" in error ? Number(error.status) : NaN;
    if (status === 409) return "This draft changed elsewhere. Reload the project before saving again.";
    if (status === 429) return "Too many requests. Wait a moment and try again.";
    if (status === 503) return "This service is unavailable right now. Your saved draft is still available.";
  }
  return "The request could not be completed. Check your connection and try again.";
}
