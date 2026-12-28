export function canManageAdminRoles(
  response: { can_manage_roles?: boolean } | null | undefined,
): boolean {
  return response?.can_manage_roles === true;
}
