export type AdminMfaAccessContext = {
  is_admin: boolean;
  aal: string | null;
  has_verified_totp: boolean;
  admin_access_ready: boolean;
};

export function requiresAdminMfa(context: AdminMfaAccessContext | null | undefined): boolean {
  return context?.is_admin === true && context.admin_access_ready !== true;
}
