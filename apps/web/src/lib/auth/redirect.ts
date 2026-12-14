/** Only current dashboard paths can be used as post-auth continuation targets. */
export function safeNextPath(value: string | null | undefined): string {
  if (!value || !value.startsWith("/") || value.startsWith("//") || value.includes("\\") || /[\u0000-\u001f]/.test(value)) return "/dashboard";
  try {
    const parsed = new URL(value, "https://image-automl.invalid");
    if (parsed.origin !== "https://image-automl.invalid") return "/dashboard";
    if (parsed.pathname !== "/dashboard" && !parsed.pathname.startsWith("/dashboard/")) return "/dashboard";
    return `${parsed.pathname}${parsed.search}${parsed.hash}`;
  } catch {
    return "/dashboard";
  }
}
