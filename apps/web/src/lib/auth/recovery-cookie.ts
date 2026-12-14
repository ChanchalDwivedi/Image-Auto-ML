import { createHmac, randomBytes, timingSafeEqual } from "node:crypto";

export const recoveryCookieName = "iaml-recovery";
const lifetimeSeconds = 600;

function secret(): string | null {
  const value = process.env.AUTH_RECOVERY_SIGNING_SECRET;
  return value && value.length >= 32 ? value : null;
}

export function createRecoveryCookie(userId: string): string | null {
  const key = secret();
  if (!key) return null;
  const expiry = Math.floor(Date.now() / 1000) + lifetimeSeconds;
  const body = `${userId}.${expiry}.${randomBytes(16).toString("hex")}`;
  const signature = createHmac("sha256", key).update(body).digest("hex");
  return `${body}.${signature}`;
}

export function validRecoveryCookie(value: string | undefined, userId: string): boolean {
  const key = secret();
  if (!key || !value) return false;
  const parts = value.split(".");
  if (parts.length !== 4 || parts[0] !== userId || !/^\d+$/.test(parts[1]) || !/^[a-f0-9]{32}$/.test(parts[2]) || !/^[a-f0-9]{64}$/.test(parts[3])) return false;
  const expiry = Number(parts[1]);
  if (!Number.isSafeInteger(expiry) || expiry < Date.now() / 1000) return false;
  const body = parts.slice(0, 3).join(".");
  const expected = createHmac("sha256", key).update(body).digest();
  return timingSafeEqual(expected, Buffer.from(parts[3], "hex"));
}

export function recoveryCookieOptions(siteOrigin: string) {
  return { httpOnly: true, secure: siteOrigin.startsWith("https:"), sameSite: "lax" as const, path: "/reset-password", maxAge: lifetimeSeconds };
}
