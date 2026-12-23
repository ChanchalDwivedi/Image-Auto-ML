export type CallbackKind = "oauth" | "email" | "recovery" | "invalid";

export function callbackKind(code: string | null, tokenHash: string | null, type: string | null): CallbackKind {
  if (code && tokenHash) return "invalid";
  if (code && code.length <= 2048) {
    if (type === null) return "oauth";
    if (type === "email" || type === "signup") return "email";
    if (type === "recovery") return "recovery";
  }
  if (tokenHash && tokenHash.length <= 2048) {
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
