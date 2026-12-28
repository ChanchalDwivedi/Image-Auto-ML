import { z } from "zod";

export const emailSchema = z.string().trim().toLowerCase().max(320, "Email is too long.").email("Enter a valid email address.");
const passwordSchema = z.string().min(12, "Use at least 12 characters.");

export const registerSchema = z.object({
  fullName: z.string().trim().min(1, "Enter your full name.").max(200, "Name is too long."),
  email: emailSchema,
  password: passwordSchema,
  confirmPassword: z.string(),
  termsAccepted: z.boolean().refine(Boolean, "Acknowledge the Terms and Privacy drafts."),
}).refine((value) => value.password === value.confirmPassword, {
  path: ["confirmPassword"], message: "Passwords do not match.",
});

export const loginSchema = z.object({
  email: emailSchema,
  password: z.string().min(1, "Enter your password."),
});
export const loginRequestSchema = loginSchema.extend({ captchaToken: z.string().trim().min(1).max(2048) });

export const forgotSchema = z.object({ email: emailSchema });
export const resetSchema = z.object({
  password: passwordSchema,
  confirmPassword: z.string(),
}).refine((value) => value.password === value.confirmPassword, {
  path: ["confirmPassword"], message: "Passwords do not match.",
});

export function passwordStrength(password: string): "weak" | "good" | "strong" {
  const variety = [/[a-z]/, /[A-Z]/, /\d/, /[^a-zA-Z\d]/].filter((pattern) => pattern.test(password)).length;
  if (password.length >= 24 || (password.length >= 16 && variety >= 3)) return "strong";
  if (password.length >= 12 && (variety >= 2 || password.length >= 20)) return "good";
  return "weak";
}

export function maskEmail(email: string): string {
  const at = email.lastIndexOf("@");
  if (at <= 0) return "your email address";
  const local = email.slice(0, at);
  return `${local[0]}${"•".repeat(Math.min(3, Math.max(1, local.length - 1)))}@${email.slice(at + 1)}`;
}
