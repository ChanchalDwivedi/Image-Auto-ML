export class DashboardApiError extends Error {
  readonly status: number;
  constructor(status: number) {
    super(status === 401 ? "Your session has expired. Sign in again." :
      status === 404 ? "This item was not found." : "The service could not load this data. Try again.");
    this.status = status;
  }
}

export async function dashboardRequest<T>(path: string, options: { method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE"; body?: unknown; signal?: AbortSignal } = {}): Promise<T> {
  const response = await fetch(`/dashboard/api/v1/${path}`, {
    method: options.method ?? "GET", body: options.body === undefined ? undefined : JSON.stringify(options.body),
    headers: options.body === undefined ? undefined : { "Content-Type": "application/json" },
    credentials: "same-origin", cache: "no-store", signal: options.signal,
  });
  if (!response.ok) throw new DashboardApiError(response.status);
  return await response.json() as T;
}

export function displayDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "Date unavailable" : date.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

export function displayStatus(value: string): string {
  return value.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}
