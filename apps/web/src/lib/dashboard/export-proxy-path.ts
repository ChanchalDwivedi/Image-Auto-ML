const UUID_SEGMENT = /^[0-9a-fA-F-]{36}$/;

/** Allow only the authenticated model export collection, status, and download routes. */
export function modelExportProxyPath(parts: string[], method: string): string | null {
  const validBase = parts[0] === "v1"
    && parts[1] === "projects"
    && UUID_SEGMENT.test(parts[2] ?? "")
    && parts[3] === "models"
    && Boolean(parts[4])
    && UUID_SEGMENT.test(parts[5] ?? "")
    && parts[6] === "exports";
  if (!validBase) return null;
  if (method === "GET" && (parts.length === 7 || (parts.length === 8 && ["status", "download"].includes(parts[7])))) {
    return `/api/${parts.join("/")}`;
  }
  if (method === "POST" && parts.length === 7) return `/api/${parts.join("/")}`;
  return null;
}
