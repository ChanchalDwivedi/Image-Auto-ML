import { NextRequest, NextResponse } from "next/server";
import { publicAuthConfig } from "@/lib/auth/config";
import { configuredApiOrigin, dashboardIdentity } from "@/lib/dashboard/server-api";

export const dynamic = "force-dynamic";

type RouteContext = { params: Promise<{ path: string[] }> };

function allowedPath(parts: string[], method: string): string | null {
  const path = parts.join("/");
  if (method === "GET" && ["v1/dashboard/summary", "v1/projects", "v1/profile", "v1/preferences"].includes(path)) return `/api/${path}`;
  if (method === "GET" && /^v1\/projects\/[0-9a-fA-F-]{36}$/.test(path)) return `/api/${path}`;
  if (method === "PATCH" && path === "v1/profile") return `/api/${path}`;
  if (method === "PATCH" && path === "v1/preferences") return `/api/${path}`;
  if (method === "PUT" && path === "v1/preferences") return `/api/${path}`;
  return null;
}

async function forward(request: NextRequest, context: RouteContext): Promise<NextResponse> {
  const identity = await dashboardIdentity();
  if (!identity) return NextResponse.json({ detail: "Authentication required" }, { status: 401, headers: { "Cache-Control": "private, no-store" } });
  const parts = (await context.params).path;
  const targetPath = allowedPath(parts, request.method);
  const origin = configuredApiOrigin();
  if (!targetPath || !origin) return NextResponse.json({ detail: "Data service unavailable" }, { status: 503, headers: { "Cache-Control": "private, no-store" } });
  let body: string | undefined;
  if (request.method !== "GET") {
    const site = publicAuthConfig();
    // Same-origin checks defend cookie-authenticated mutation routes from CSRF.
    if (!site || request.headers.get("origin") !== site.siteOrigin || request.headers.get("content-type")?.split(";")[0] !== "application/json") {
      return NextResponse.json({ detail: "Request not allowed" }, { status: 403, headers: { "Cache-Control": "private, no-store" } });
    }
    if (Number(request.headers.get("content-length") ?? 0) > 8192) return NextResponse.json({ detail: "Request too large" }, { status: 413, headers: { "Cache-Control": "private, no-store" } });
    body = await request.text();
    if (new TextEncoder().encode(body).length > 8192) return NextResponse.json({ detail: "Request too large" }, { status: 413, headers: { "Cache-Control": "private, no-store" } });
  }
  try {
    const url = new URL(targetPath, origin);
    if (request.method === "GET") url.search = request.nextUrl.search;
    const response = await fetch(url, { method: request.method, body,
      headers: { Authorization: `Bearer ${identity.accessToken}`, ...(body ? { "Content-Type": "application/json" } : {}) },
      cache: "no-store", signal: AbortSignal.timeout(5000) });
    const content = await response.text();
    if (content.length > 200000) throw new Error("oversized API response");
    return new NextResponse(content, { status: response.status,
      headers: { "Content-Type": "application/json", "Cache-Control": "private, no-store" } });
  } catch {
    return NextResponse.json({ detail: "Data service unavailable" }, { status: 503, headers: { "Cache-Control": "private, no-store" } });
  }
}

export const GET = forward;
export const PATCH = forward;
export const PUT = forward;
