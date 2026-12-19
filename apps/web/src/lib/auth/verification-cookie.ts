import { createHmac, randomBytes, timingSafeEqual } from "node:crypto";

export const verificationCookieName = "iaml-verification";
const lifetimeSeconds = 600;

function secret(): string | null {
  const value = process.env.AUTH_RECOVERY_SIGNING_SECRET;
  return value && value.length >= 32 ? value : null;
}

export function createVerificationCookie(userId: string): string | null {
  const key = secret();
  if (!key) return null;
  const expiry = Math.floor(Date.now() / 1000) + lifetimeSeconds;
  const body = `${userId}.${expiry}.${randomBytes(16).toString("hex")}`;
  const signature = createHmac("sha256", key).update(body).digest("hex");
  return `${body}.${signature}`;
}

export function verifiedUserId(value: string | undefined): string | null {
  const key = secret();
  if (!key || !value) return null;
  const parts = value.split(".");
  if (parts.length !== 4 || !parts[0] || !/^\d+$/.test(parts[1]) || !/^[a-f0-9]{32}$/.test(parts[2]) || !/^[a-f0-9]{64}$/.test(parts[3])) return null;
  const expiry = Number(parts[1]);
  if (!Number.isSafeInteger(expiry) || expiry < Date.now() / 1000) return null;
  const body = parts.slice(0, 3).join(".");
  const expected = createHmac("sha256", key).update(body).digest();
  const actual = Buffer.from(parts[3], "hex");
  return actual.length === expected.length && timingSafeEqual(expected, actual) ? parts[0] : null;
}

export function verificationCookieOptions(siteOrigin: string) {
  return { httpOnly: true, secure: siteOrigin.startsWith("https:"), sameSite: "lax" as const, path: "/verify-email", maxAge: lifetimeSeconds };
}
