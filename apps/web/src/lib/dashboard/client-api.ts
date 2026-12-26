export class DashboardApiError extends Error {
  readonly status: number;
  constructor(status: number) {
    super(status === 401 ? "Your session has expired. Sign in again." :
      status === 403 ? "You don’t have permission to do that." :
      status === 404 ? "We couldn’t find that item." :
      status === 409 ? "This item has changed. Refresh the page and try again." :
      status === 429 ? "Too many requests. Please wait a moment and try again." :
      status >= 500 ? "The service is currently unavailable. Please try again shortly." :
      "We couldn’t complete that request. Please check your information and try again.");
    this.status = status;
  }
}

export async function dashboardRequest<T>(path: string, options: { method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE"; body?: unknown; signal?: AbortSignal; headers?: Record<string, string> } = {}): Promise<T> {
  const response = await fetch(`/dashboard/api/v1/${path}`, {
    method: options.method ?? "GET", body: options.body === undefined ? undefined : JSON.stringify(options.body),
    headers: options.body === undefined ? options.headers : { "Content-Type": "application/json", ...options.headers },
    credentials: "same-origin", cache: "no-store", signal: options.signal,
  });
  if (!response.ok) {
    throw new DashboardApiError(response.status);
  }
  return await response.json() as T;
}

export type RenameProjectResponse = { id: string; name: string; revision: number };

export function renameProject(id: string, revision: number, name: string): Promise<RenameProjectResponse> {
  return dashboardRequest<RenameProjectResponse>(`projects/${encodeURIComponent(id)}/rename`, {
    method: "PATCH", body: { expected_revision: revision, name },
  });
}

export function deleteProject(id: string, revision: number, name: string): Promise<{ project_id: string; state: string }> {
  return dashboardRequest<{ project_id: string; state: string }>(
    `projects/${encodeURIComponent(id)}?expected_revision=${encodeURIComponent(revision)}`,
    { method: "DELETE", body: {}, headers: { "X-Confirm-Project-Name": name } },
  );
}

export function displayDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Date unavailable" : date.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

export function displayStatus(value: string): string {
  return value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}
