export type CallbackKind = "oauth" | "email" | "recovery" | "invalid";

export function callbackKind(code: string | null, tokenHash: string | null, type: string | null): CallbackKind {
  if (code !== null && tokenHash !== null) return "invalid";
  if (code !== null && code.length > 0 && code.length <= 2048 && /^[A-Za-z0-9._~-]+$/.test(code)) {
    if (type === null) return "oauth";
    if (type === "email" || type === "signup") return "email";
    if (type === "recovery") return "recovery";
  }
  // Supabase email action token hashes are fixed length SHA-256 hex digests.
  // Reject malformed values before sending them to the Auth service.
  if (tokenHash !== null && /^[a-fA-F0-9]{64}$/.test(tokenHash)) {
    if (type === "recovery") return "recovery";
    if (type === "email" || type === "signup") return "email";
  }
  return "invalid";
}

export function callbackErrorPath(type: string | null): string {
  if (type === "recovery") return "/reset-password?state=invalid";
  if (type === "email" || type === "signup") return "/verify-email?state=invalid";
  return "/login?state=oauth-error";
}
