import { NextRequest, NextResponse } from "next/server";
import { publicAuthConfig } from "@/lib/auth/config";
import { configuredApiOrigin, dashboardIdentity } from "@/lib/dashboard/server-api";
import { modelExportProxyPath } from "@/lib/dashboard/export-proxy-path";
import { readBoundedBody } from "@/lib/security/bounded-body";
import { safeLogPath } from "@/lib/security/safe-log";

export const dynamic = "force-dynamic";

type RouteContext = { params: Promise<{ path: string[] }> };

function allowedPath(parts: string[], method: string): string | null {
  const path = parts.join("/");
  const processingPath = parts.length >= 4 && parts[0] === "v1" && parts[1] === "projects" && /^[0-9a-fA-F-]{36}$/.test(parts[2]) && parts[3] === "processing" && (parts.length === 4 || (parts.length === 5 && ["events", "stream"].includes(parts[4])));
  if (method === "GET" && processingPath) return `/api/${path}`;
  const evaluationPath = parts.length >= 4 && parts[0] === "v1" && parts[1] === "projects" && /^[0-9a-fA-F-]{36}$/.test(parts[2]) && parts[3] === "evaluation" && (parts.length === 4 || (parts.length === 5 && parts[4] === "latest"));
  if (method === "GET" && evaluationPath) return `/api/${path}`;
  const modelPath = parts.length === 6 && parts[0] === "v1" && parts[1] === "projects" && /^[0-9a-fA-F-]{36}$/.test(parts[2]) && parts[3] === "models" && /^[A-Za-z0-9._-]{1,64}$/.test(parts[4]) && /^[0-9a-fA-F-]{36}$/.test(parts[5]);
  if (method === "GET" && modelPath) return `/api/${path}`;
  const playgroundPath = parts.length === 6
    && parts[0] === "v1"
    && parts[1] === "projects"
    && /^[0-9a-fA-F-]{36}$/.test(parts[2])
    && parts[3] === "models"
    && /^[0-9a-fA-F-]{36}$/.test(parts[4])
    && parts[5] === "playground";
  if (["GET", "POST"].includes(method) && playgroundPath) return `/api/${path}`;
  const predictionPath = parts.length === 7
    && parts[0] === "v1" && parts[1] === "projects"
    && /^[0-9a-fA-F-]{36}$/.test(parts[2]) && parts[3] === "models"
    && parts[4].length > 0 && /^[0-9a-fA-F-]{36}$/.test(parts[5]) && parts[6] === "predict";
  if (method === "POST" && predictionPath) return `/api/${path}`;
  const feedbackPath = parts.length === 4
    && parts[0] === "v1" && parts[1] === "predictions"
    && /^[0-9a-fA-F-]{36}$/.test(parts[2]) && parts[3] === "feedback";
  if (method === "POST" && feedbackPath) return `/api/${path}`;
  // Export and report reads are intentionally explicit: downloads must never
  // turn this proxy into a general-purpose API forwarder.
  const modelExportTarget = modelExportProxyPath(parts, method);
  if (modelExportTarget) return modelExportTarget;
  const chartPath = parts.length === 8
    && parts[0] === "v1" && parts[1] === "projects"
    && /^[0-9a-fA-F-]{36}$/.test(parts[2]) && parts[3] === "models"
    && parts[4].length > 0 && /^[0-9a-fA-F-]{36}$/.test(parts[5])
    && parts[6] === "charts" && /^[a-z_]+$/.test(parts[7]);
  if (method === "GET" && chartPath) return `/api/${path}`;
  const reportPath = parts.length === 6
    && parts[0] === "v1"
    && parts[1] === "projects"
    && /^[0-9a-fA-F-]{36}$/.test(parts[2])
    && parts[3] === "reports"
    && ["comparison", "dashboard", "dataset", "evaluation"].includes(parts[4])
    && ["status", "download"].includes(parts[5]);
  if (method === "GET" && reportPath) return `/api/${path}`;
  const reportCreatePath = parts.length === 5
    && parts[0] === "v1" && parts[1] === "projects" && /^[0-9a-fA-F-]{36}$/.test(parts[2])
    && parts[3] === "reports" && ["comparison", "dataset", "evaluation"].includes(parts[4]);
  if (method === "POST" && reportCreatePath) return `/api/${path}`;
  if (method === "GET" && ["v1/dashboard/summary", "v1/projects", "v1/profile", "v1/preferences"].includes(path)) return `/api/${path}`;
  if (method === "GET" && path === "v1/auth/access-context") return `/api/${path}`;
  if (method === "GET" && path === "v1/admin/overview") return `/api/${path}`;
  if (method === "GET" && path === "v1/admin/users") return `/api/${path}`;
  if (method === "GET" && parts.length === 3 && parts[0] === "v1" && parts[1] === "admin"
      && ["projects", "jobs", "resources", "providers", "analytics", "feedback", "logs", "settings"].includes(parts[2])) return `/api/${path}`;
  if (method === "PATCH" && parts.length === 5 && parts[0] === "v1" && parts[1] === "admin" && parts[2] === "users"
      && /^[0-9a-fA-F-]{36}$/.test(parts[3]) && parts[4] === "role") return `/api/${path}`;
  if (method === "PATCH" && parts.length === 4 && parts[0] === "v1" && parts[1] === "admin" && parts[2] === "feedback"
      && /^[0-9a-fA-F-]{36}$/.test(parts[3])) return `/api/${path}`;
  if (method === "GET" && ["v1/notifications", "v1/notifications/summary", "v1/notifications/capabilities"].includes(path)) return `/api/${path}`;
  const assistantSessionPath = parts.length === 4 && parts[0] === "v1" && parts[1] === "assistant" && parts[2] === "sessions" && /^[0-9a-fA-F-]{36}$/.test(parts[3]);
  if (method === "GET" && path === "v1/assistant/sessions") return `/api/${path}`;
  if (method === "GET" && assistantSessionPath) return `/api/${path}`;
  if (method === "DELETE" && assistantSessionPath) return `/api/${path}`;
  if (method === "POST" && path === "v1/assistant/messages") return `/api/${path}`;
  if (method === "POST" && path === "v1/account/deletion") return `/api/${path}`;
  if (method === "GET" && /^v1\/projects\/[0-9a-fA-F-]{36}$/.test(path)) return `/api/${path}`;
  if (method === "GET" && /^v1\/projects\/[0-9a-fA-F-]{36}\/draft$/.test(path)) return `/api/${path}`;
  if (method === "POST" && path === "v1/projects") return `/api/${path}`;
  if (method === "POST" && path === "v1/notifications/read-all") return `/api/${path}`;
  if (method === "DELETE" && path === "v1/notifications") return `/api/${path}`;
  if (method === "PATCH" && parts.length === 4 && parts[0] === "v1" && parts[1] === "notifications" && /^[0-9a-fA-F-]{36}$/.test(parts[2]) && parts[3] === "read") return `/api/${path}`;
  if ((method === "PUT" || method === "DELETE") && path === "v1/notifications/push-subscription") return `/api/${path}`;
  const processingMutation = parts.length >= 4 && parts[0] === "v1" && parts[1] === "projects" && /^[0-9a-fA-F-]{36}$/.test(parts[2]) && parts[3] === "processing" && (parts.length === 4 || (parts.length === 5 && ["cancel", "retry"].includes(parts[4])));
  if (method === "POST" && processingMutation) return `/api/${path}`;
  if (method === "PATCH" && /^v1\/projects\/[0-9a-fA-F-]{36}$/.test(path)) return `/api/${path}`;
  if (method === "PATCH" && /^v1\/projects\/[0-9a-fA-F-]{36}\/rename$/.test(path)) return `/api/${path}`;
  if (method === "POST" && /^v1\/projects\/[0-9a-fA-F-]{36}\/(analyze|analysis\/confirm|train)$/.test(path)) return `/api/${path}`;
  if (method === "PATCH" && path === "v1/profile") return `/api/${path}`;
  if (method === "PATCH" && path === "v1/preferences") return `/api/${path}`;
  if (method === "PUT" && path === "v1/preferences") return `/api/${path}`;
  if (method === "DELETE" && parts.length === 3 && parts[0] === "v1" && parts[1] === "projects" && /^[0-9a-fA-F-]{36}$/.test(parts[2])) return `/api/${path}`;
  return null;
}

async function forward(request: NextRequest, context: RouteContext): Promise<NextResponse> {
  const identity = await dashboardIdentity();
  if (!identity) return NextResponse.json({ detail: "Authentication required" }, { status: 401, headers: { "Cache-Control": "private, no-store" } });
  const parts = (await context.params).path;
  const targetPath = allowedPath(parts, request.method);
  const origin = configuredApiOrigin();
  if (!targetPath || !origin) {
    console.warn(`dashboard_proxy_unavailable method=${request.method} path=${safeLogPath(parts)} target=${targetPath ? "set" : "missing"} origin=${origin ? "set" : "missing"}`);
    return NextResponse.json({ detail: "Data service unavailable" }, { status: 503, headers: { "Cache-Control": "private, no-store" } });
  }
  let body: BodyInit | undefined;
  if (request.method !== "GET") {
    const site = publicAuthConfig();
    const binaryPrediction = parts.length === 7 && parts[6] === "predict";
    // Same-origin checks defend cookie-authenticated mutation routes from CSRF.
    const contentType = request.headers.get("content-type")?.split(";")[0] ?? "";
    if (!site || request.headers.get("origin") !== site.siteOrigin || (!binaryPrediction && contentType !== "application/json") || (binaryPrediction && !["image/jpeg", "image/png"].includes(contentType))) {
      return NextResponse.json({ detail: "Request not allowed" }, { status: 403, headers: { "Cache-Control": "private, no-store" } });
    }
    const declaredLength = Number(request.headers.get("content-length") ?? 0);
    if (declaredLength > (binaryPrediction ? 10_000_000 : 8192)) return NextResponse.json({ detail: "Request too large" }, { status: 413, headers: { "Cache-Control": "private, no-store" } });
    let boundedBody: ArrayBuffer | null;
    try {
      boundedBody = await readBoundedBody(request.body, binaryPrediction ? 10_000_000 : 8192);
    } catch {
      return NextResponse.json({ detail: "Invalid request body" }, { status: 400, headers: { "Cache-Control": "private, no-store" } });
    }
    if (boundedBody === null) return NextResponse.json({ detail: "Request too large" }, { status: 413, headers: { "Cache-Control": "private, no-store" } });
    body = binaryPrediction ? boundedBody : new TextDecoder().decode(boundedBody);
  }
  const correlationId = crypto.randomUUID().replaceAll("-", "");
  try {
    const url = new URL(targetPath, origin);
    // Preserve query parameters for every forwarded method. Lifecycle DELETE
    // uses expected_revision as a query parameter and must not lose it at the
    // authenticated proxy boundary.
    url.search = request.nextUrl.search;
    const idempotencyKey = targetPath.endsWith("/processing") ? request.headers.get("idempotency-key") : null;
    if (idempotencyKey && (idempotencyKey.length < 8 || idempotencyKey.length > 128)) {
      return NextResponse.json({ detail: "Invalid request key" }, { status: 400, headers: { "Cache-Control": "private, no-store" } });
    }
    // The Gemini adapter has a bounded 10-second request timeout and may make
    // one bounded transient retry. Keep the authenticated proxy alive long
    // enough to return the backend's classified result instead of converting a
    // still-running provider call into a generic 503.
    const response = await fetch(url, { method: request.method, body,
        headers: { Authorization: `Bearer ${identity.accessToken}`, ...(body ? { "Content-Type": request.headers.get("content-type") ?? "application/json" } : {}),
        ...(idempotencyKey ? { "Idempotency-Key": idempotencyKey } : {}),
        ...(request.method === "DELETE" && request.headers.get("X-Confirm-Project-Name")
          ? { "X-Confirm-Project-Name": request.headers.get("X-Confirm-Project-Name")! }
          : {}),
        "X-Request-Correlation": correlationId },
      cache: "no-store",
      // Processing streams are intentionally long-lived. A fixed proxy timeout
      // cuts the SSE body mid-chunk before the worker reaches a terminal state.
      signal: targetPath.endsWith("/processing/stream") ? request.signal : AbortSignal.timeout(30000) });
    console.info(`dashboard_proxy_response method=${request.method} path=${safeLogPath(parts)} status=${response.status}`);
    if (targetPath.endsWith("/processing/stream")) {
      return new NextResponse(response.body, { status: response.status,
        headers: { "Content-Type": "text/event-stream", "Cache-Control": "no-cache, no-transform" } });
    }
    const binaryDownload = (parts.length === 8 && parts[5] && parts[6] === "exports" && parts[7] === "download")
      || (parts.length === 6 && parts[3] === "reports" && parts[5] === "download")
      || (parts.length === 8 && parts[6] === "charts");
    if (binaryDownload && response.ok) {
      const content = await response.arrayBuffer();
      if (content.byteLength > 50_000_000) throw new Error("oversized download");
      return new NextResponse(content, { status: response.status,
        headers: { "Content-Type": response.headers.get("content-type") ?? "application/octet-stream",
          "Content-Disposition": response.headers.get("content-disposition") ?? "attachment",
          "Cache-Control": "private, no-store" } });
    }
    const content = await response.text();
    if (content.length > 200000) throw new Error("oversized API response");
    return new NextResponse(content, { status: response.status,
      headers: { "Content-Type": "application/json", "Cache-Control": "private, no-store" } });
  } catch (error) {
    console.warn(`dashboard_proxy_failure method=${request.method} path=${safeLogPath(parts)} error=${error instanceof Error ? error.name : "unknown"}`);
    console.warn(`dashboard_proxy_failure correlation=${correlationId}`);
    return NextResponse.json({ detail: "Data service unavailable" }, { status: 503, headers: { "Cache-Control": "private, no-store" } });
  }
}

export const GET = forward;
export const POST = forward;
export const PATCH = forward;
export const PUT = forward;
export const DELETE = forward;
