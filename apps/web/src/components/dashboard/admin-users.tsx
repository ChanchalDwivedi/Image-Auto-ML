"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import { canManageAdminRoles } from "@/lib/dashboard/admin-access";

type AdminUser = {
  user_id: string;
  full_name: string;
  email: string;
  role: "user" | "admin";
  created_at: string;
  is_owner: boolean;
};
type AdminUsersResponse = {
  users: AdminUser[];
  total: number;
  page: number;
  page_size: number;
  owner_configured: boolean;
  can_manage_roles: boolean;
  viewer_user_id: string;
};
type RoleResult = { user_id: string; role: "user" | "admin" };

function queryPath(search: string, page: number, role?: "admin") {
  const params = new URLSearchParams({ page: String(page), page_size: "25" });
  if (search) params.set("search", search);
  if (role) params.set("role", role);
  return `admin/users?${params.toString()}`;
}

function userLabel(user: AdminUser) {
  return user.full_name.trim() || user.email || "Unnamed user";
}

export default function AdminUsers() {
  const queryClient = useQueryClient();
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [userPage, setUserPage] = useState(1);
  const [adminPage, setAdminPage] = useState(1);
  const [roleTarget, setRoleTarget] = useState<AdminUser | null>(null);
  const [confirmation, setConfirmation] = useState("");
  const [notice, setNotice] = useState("");
  const roleDialogRef = useRef<HTMLElement>(null);

  const admins = useQuery({
    queryKey: ["admin", "users", "admins", adminPage],
    queryFn: ({ signal }) => dashboardRequest<AdminUsersResponse>(queryPath("", adminPage, "admin"), { signal }),
    retry: false,
  });
  const users = useQuery({
    queryKey: ["admin", "users", "directory", search, userPage],
    queryFn: ({ signal }) => dashboardRequest<AdminUsersResponse>(queryPath(search, userPage), { signal }),
    retry: false,
  });
  const changeRole = useMutation({
    mutationFn: ({ target, role, phrase }: { target: AdminUser; role: "user" | "admin"; phrase: string }) =>
      dashboardRequest<RoleResult>(`admin/users/${encodeURIComponent(target.user_id)}/role`, {
        method: "PATCH", body: { role, confirmation: phrase },
      }),
    onSuccess: async (_result, variables) => {
      setNotice(`${userLabel(variables.target)} is now ${variables.role === "admin" ? "an administrator" : "a user"}.`);
      setRoleTarget(null);
      setConfirmation("");
      await queryClient.invalidateQueries({ queryKey: ["admin", "users"] });
    },
  });

  function applySearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSearch(searchInput.trim());
    setUserPage(1);
    setNotice("");
  }

  const requestedRole = roleTarget?.role === "admin" ? "user" : "admin";
  const requiredPhrase = requestedRole === "admin" ? "MAKE ADMIN" : "REMOVE ADMIN";
  const ownerConfigured = admins.data?.owner_configured ?? users.data?.owner_configured ?? false;

  useEffect(() => {
    if (!roleTarget || !roleDialogRef.current) return;
    const dialog = roleDialogRef.current;
    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    dialog.querySelector<HTMLElement>("[data-dialog-initial-focus]")?.focus();
    function handleDialogKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setRoleTarget(null);
        setConfirmation("");
        return;
      }
      if (event.key !== "Tab") return;
      const controls = Array.from(dialog.querySelectorAll<HTMLElement>("button:not([disabled]), input:not([disabled])"));
      const first = controls[0];
      const last = controls.at(-1);
      if (!first || !last) return;
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }
    document.addEventListener("keydown", handleDialogKey);
    return () => {
      document.removeEventListener("keydown", handleDialogKey);
      if (previousFocus?.isConnected) previousFocus.focus();
      else document.getElementById("admin-user-search")?.focus();
    };
  }, [roleTarget]);

  return <div className="admin-users-page">
    <header className="app-page-head"><div><span className="eyebrow">Administration</span><h2>User Management</h2><p>Review platform accounts and roles.</p></div></header>
    {notice && <p className="admin-action-notice" role="status">{notice}</p>}
    {!ownerConfigured && (admins.isSuccess || users.isSuccess) && <p className="admin-owner-config-warning" role="status">No Owner is configured yet. Set the server-only <code>ADMIN_OWNER_USER_ID</code> to the UUID of the designated owner account, and ensure that account has the admin role.</p>}
    {ownerConfigured && users.data && !canManageAdminRoles(users.data) && <p className="admin-owner-config-warning" role="status">Administrator permissions can only be managed by the website owner.</p>}

    <section className="admin-users-section" aria-labelledby="admin-administrators-heading">
      <div className="admin-users-section-heading"><div><h3 id="admin-administrators-heading">Administrators</h3><p>Accounts with platform-wide administrator access.</p></div>{admins.data && <span>{admins.data.total} total</span>}</div>
      {admins.isPending ? <p className="admin-users-state" role="status">Loading administrators…</p> : admins.isError ? <p className="admin-users-state" role="alert">Administrator accounts could not be loaded. <button type="button" onClick={() => void admins.refetch()}>Retry</button></p> : admins.data.users.length === 0 ? <p className="admin-users-state">No administrator accounts were returned.</p> : <>
        <ul className="admin-user-list" aria-label="Administrator accounts">{admins.data.users.map((user) => <li className="admin-user-row" key={user.user_id}><div className="admin-user-identity"><strong>{userLabel(user)}</strong><span>{user.email}</span></div><div className="admin-user-badges"><span className="admin-role-badge">Administrator</span>{user.is_owner && <span className="admin-owner-badge">Owner</span>}</div></li>)}</ul>
        <div className="admin-user-pagination"><span>Page {admins.data.page} of {Math.max(1, Math.ceil(admins.data.total / admins.data.page_size))}</span><div><button type="button" onClick={() => setAdminPage((value) => Math.max(1, value - 1))} disabled={adminPage <= 1}>Previous</button><button type="button" onClick={() => setAdminPage((value) => value + 1)} disabled={adminPage * admins.data.page_size >= admins.data.total}>Next</button></div></div>
      </>}
    </section>

    <section className="admin-users-section" aria-labelledby="admin-directory-heading">
      <div className="admin-users-section-heading"><div><h3 id="admin-directory-heading">All platform users</h3><p>Search by name or email, then choose whether an account should be an administrator.</p></div>{users.data && <span>{users.data.total} users</span>}</div>
      <form className="admin-user-search" role="search" onSubmit={applySearch}><label htmlFor="admin-user-search">Search users</label><input id="admin-user-search" type="search" maxLength={100} value={searchInput} onChange={(event) => setSearchInput(event.target.value)} placeholder="Name or email address" /><button className="app-button app-button-primary" type="submit">Search</button></form>
      {users.isPending ? <p className="admin-users-state" role="status">Loading platform users…</p> : users.isError ? <p className="admin-users-state" role="alert">Platform users could not be loaded. <button type="button" onClick={() => void users.refetch()}>Retry</button></p> : users.data.users.length === 0 ? <p className="admin-users-state">No users match this search.</p> : <>
        <ul className="admin-user-list" aria-label="Platform users">{users.data.users.map((user) => <li className="admin-user-row" key={user.user_id}><div className="admin-user-identity"><strong>{userLabel(user)}</strong><span>{user.email}</span></div><div className="admin-user-badges">{user.is_owner ? <><span className="admin-role-badge">Administrator</span><span className="admin-owner-badge">Owner</span></> : user.user_id === users.data.viewer_user_id ? <span className="admin-role-badge">You · {user.role === "admin" ? "Administrator" : "User"}</span> : <><span className={user.role === "admin" ? "admin-role-badge" : "admin-user-badge"}>{user.role === "admin" ? "Administrator" : "User"}</span>{canManageAdminRoles(users.data) ? <button className={user.role === "admin" ? "admin-role-action is-revoke" : "admin-role-action"} type="button" onClick={() => { changeRole.reset(); setRoleTarget(user); setConfirmation(""); setNotice(""); }}>{user.role === "admin" ? "Remove admin" : "Make admin"}</button> : null}</>}</div></li>)}</ul>
        <div className="admin-user-pagination"><span>Page {users.data.page} of {Math.max(1, Math.ceil(users.data.total / users.data.page_size))}</span><div><button type="button" onClick={() => setUserPage((value) => Math.max(1, value - 1))} disabled={userPage <= 1}>Previous</button><button type="button" onClick={() => setUserPage((value) => value + 1)} disabled={userPage * users.data.page_size >= users.data.total}>Next</button></div></div>
      </>}
    </section>

    {roleTarget && <div className="app-dialog-backdrop" role="presentation"><section ref={roleDialogRef} className="app-dialog admin-role-dialog" role="alertdialog" aria-modal="true" aria-labelledby="admin-role-dialog-title" aria-describedby="admin-role-dialog-description"><h2 id="admin-role-dialog-title">{requestedRole === "admin" ? "Grant administrator access?" : "Remove administrator access?"}</h2><p id="admin-role-dialog-description">{requestedRole === "admin" ? `${userLabel(roleTarget)} will be able to view platform-wide user and operational information and manage administrator roles.` : `${userLabel(roleTarget)} will lose access to the admin panel and platform-wide administration.`} This action will be recorded in the audit log.</p><label htmlFor="admin-role-confirmation">Type <strong>{requiredPhrase}</strong> to confirm</label><input id="admin-role-confirmation" data-dialog-initial-focus autoComplete="off" value={confirmation} onChange={(event) => setConfirmation(event.target.value)} disabled={changeRole.isPending} aria-invalid={confirmation.length > 0 && confirmation !== requiredPhrase} />{changeRole.isError && <p className="admin-role-error" role="alert">The role change could not be completed. Refresh the list and try again.</p>}<div className="admin-role-dialog-actions"><button className="app-button" type="button" onClick={() => { setRoleTarget(null); setConfirmation(""); changeRole.reset(); }} disabled={changeRole.isPending}>Cancel</button><button className="app-button app-button-primary" type="button" onClick={() => roleTarget && changeRole.mutate({ target: roleTarget, role: requestedRole, phrase: requiredPhrase })} disabled={changeRole.isPending || confirmation !== requiredPhrase}>{changeRole.isPending ? "Saving role…" : requestedRole === "admin" ? "Grant admin access" : "Remove admin access"}</button></div></section></div>}
  </div>;
}
