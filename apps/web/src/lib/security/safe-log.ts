/** Keep untrusted text out of log control characters and bound log size. */
export function safeLogField(value: unknown, maxLength = 80): string {
  return String(value ?? "none")
    .replace(/[^A-Za-z0-9_.-]/g, "_")
    .slice(0, Math.max(0, maxLength));
}

export function safeLogPath(parts: string[]): string {
  return parts.map((part) => safeLogField(part, 64)).join("/").slice(0, 256);
}
