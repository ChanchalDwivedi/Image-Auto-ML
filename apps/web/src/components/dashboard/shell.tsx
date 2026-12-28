"use client";

import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { QueryClient, QueryClientProvider, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, ChevronLeft, ChevronRight, CircleHelp, FolderOpen, LayoutDashboard, Moon, Sun,
  LogOut, Menu, Plus, Settings, Shield, UserRound, X } from "lucide-react";
import { ThemeSelect } from "@/components/theme-select";
import { browserAuth, clearPrivateBrowserCaches } from "@/lib/auth/browser";
import { dashboardRequest } from "@/lib/dashboard/client-api";
import type { Preferences, Profile } from "@/lib/dashboard/types";
import { NotificationBell } from "@/components/dashboard/notification-bell";
import { NotificationToasts } from "@/components/dashboard/notification-toasts";
import { BrandLogo } from "@/components/brand-logo";
import { persistOfflineQueries, restoreOfflineQueries } from "@/lib/dashboard/offline-cache";

type ShellProps = { userId: string; email: string; initialProfile: Profile | null; children: React.ReactNode };

const subscribeOnlineState = (callback: () => void) => {
  window.addEventListener("online", callback);
  window.addEventListener("offline", callback);
  return () => { window.removeEventListener("online", callback); window.removeEventListener("offline", callback); };
};
const getOnlineState = () => navigator.onLine;
const getServerOnlineState = () => true;

const nav = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/dashboard/projects", label: "My Projects", icon: FolderOpen },
  { href: "/dashboard/projects/new", label: "Create Project", icon: Plus },
  { href: "/dashboard/user-manual", label: "User Manual", icon: BookOpen },
  { href: "/dashboard/help", label: "Help & Support", icon: CircleHelp },
];

function DashboardTheme() {
  const queryClient = useQueryClient();
  const [saveError, setSaveError] = useState(false);
  const [saving, setSaving] = useState(false);
  const preferences = useQuery({ queryKey: ["preferences"],
    queryFn: ({ signal }) => dashboardRequest<Preferences>("preferences", { signal }), retry: 1 });
  async function change(theme: Preferences["theme"]) {
    if (!preferences.data || saving) return;
    setSaving(true);
    setSaveError(false);
    try {
      const saved = await dashboardRequest<Preferences>("preferences", { method: "PATCH", body: { theme } });
      queryClient.setQueryData<Preferences>(["preferences"], (current) => current ? { ...current, theme, updated_at: saved.updated_at } : saved);
      document.documentElement.dataset.theme = theme === "dark" ? "dark" : "light";
      try { localStorage.setItem("image-automl-theme", theme); window.dispatchEvent(new Event("image-automl-theme-change")); } catch { /* The server preference is saved. */ }
    } catch { setSaveError(true); await preferences.refetch(); }
    finally { setSaving(false); }
  }
  if (!preferences.data) return <ThemeSelect />;
  const selectedTheme = preferences.data.theme === "dark" ? "dark" : "light";
  const dark = selectedTheme === "dark";
  return <><button className={`theme-switch${dark ? " is-dark" : ""}`} type="button" role="switch" aria-label="Dark mode"
    aria-checked={dark} disabled={saving} onClick={() => void change(dark ? "light" : "dark")}>
    <span className="theme-switch-scenery" aria-hidden="true"><span className="theme-sun" /><span className="theme-moon"><Moon size={23} fill="currentColor" strokeWidth={1.5} /></span>
      <span className="theme-mountain theme-mountain-back" /><span className="theme-mountain theme-mountain-front" /></span>
    <span className="theme-switch-thumb" aria-hidden="true">{dark ? <Moon size={25} fill="currentColor" /> : <Sun size={25} fill="currentColor" />}</span>
    <span className="sr-only">{dark ? "Switch to light mode" : "Switch to dark mode"}</span></button>
    {saveError && <span className="app-top-error" role="alert">Theme could not be saved.</span>}</>;
}

function DashboardLogout() {
  const queryClient = useQueryClient();
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  async function signOut() {
    if (busy) return;
    setBusy(true); setError(false);
    try {
      const auth = browserAuth();
      if (!auth) throw new Error("Auth unavailable");
      await fetch("/api/auth/audit-logout", { method: "POST", credentials: "same-origin", cache: "no-store" });
      const { error: signOutError } = await auth.auth.signOut({ scope: "local" });
      if (signOutError) throw signOutError;
      queryClient.clear();
      await clearPrivateBrowserCaches();
      try { sessionStorage.removeItem("image-automl-pending-email"); } catch { /* Optional state. */ }
      router.replace("/login"); router.refresh();
    } catch { setError(true); }
    finally { setBusy(false); }
  }
  return <><button type="button" onClick={signOut} disabled={busy}><LogOut size={17} aria-hidden="true" /> {busy ? "Signing out…" : "Logout"}</button>
    {error && <span role="alert">Sign-out could not be confirmed. Try again.</span>}</>;
}

function DashboardChrome({ userId, email, initialProfile, children }: ShellProps) {
  const path = usePathname();
  const queryClient = useQueryClient();
  const [drawer, setDrawer] = useState(false);
  const [identityChanged, setIdentityChanged] = useState(false);
  const [preferenceError, setPreferenceError] = useState(false);
  const [preferenceSaving, setPreferenceSaving] = useState(false);
  const online = useSyncExternalStore(subscribeOnlineState, getOnlineState, getServerOnlineState);
  const offline = !online;
  const sidebarRef = useRef<HTMLElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const menuRef = useRef<HTMLButtonElement>(null);
  const accountMenuRef = useRef<HTMLDivElement>(null);
  const accountMenuTriggerRef = useRef<HTMLButtonElement>(null);
  const [accountMenuOpen, setAccountMenuOpen] = useState(false);
  const wasDrawerOpen = useRef(false);
  const [collapsedOverride, setCollapsedOverride] = useState<boolean | null>(null);
  const preferences = useQuery({ queryKey: ["preferences"],
    queryFn: ({ signal }) => dashboardRequest<Preferences>("preferences", { signal }), retry: 1 });
  const collapsed = collapsedOverride ?? preferences.data?.sidebar_collapsed ?? false;
  useEffect(() => {
    const onOnline = () => { persistOfflineQueries(queryClient, userId); };
    // Never hydrate private persisted data over a live session. Online loads
    // must begin from the authenticated API so deleted or changed resources
    // cannot remain visible as current. Restoration is only for an offline
    // session that has no live source of truth.
    if (!navigator.onLine) restoreOfflineQueries(queryClient, userId);
    window.addEventListener("online", onOnline);
    const unsubscribe = queryClient.getQueryCache().subscribe(() => persistOfflineQueries(queryClient, userId));
    return () => { window.removeEventListener("online", onOnline); unsubscribe(); };
  }, [queryClient, userId]);
  useEffect(() => {
    const auth = browserAuth();
    const subscription = auth?.auth.onAuthStateChange((event, session) => {
      if (event === "SIGNED_OUT" || (session?.user.id && session.user.id !== userId)) {
        queryClient.clear();
        setIdentityChanged(true);
        void clearPrivateBrowserCaches().finally(() => {
          window.location.replace(event === "SIGNED_OUT" ? "/login" : "/dashboard");
        });
      }
    });
    return () => subscription?.data.subscription.unsubscribe();
  }, [queryClient, userId]);
  useEffect(() => {
    if (!drawer) {
      if (wasDrawerOpen.current) menuRef.current?.focus();
      wasDrawerOpen.current = false;
      return;
    }
    wasDrawerOpen.current = true;
    closeRef.current?.focus();
    function handleKey(event: KeyboardEvent) {
      if (event.key === "Escape") { setDrawer(false); return; }
      if (event.key !== "Tab" || !sidebarRef.current) return;
      const items = Array.from(sidebarRef.current.querySelectorAll<HTMLElement>("a[href], button:not([disabled])"))
        .filter((item) => item.getClientRects().length > 0);
      const first = items[0]; const last = items.at(-1);
      if (!first || !last) return;
      if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
      else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
    }
    document.addEventListener("keydown", handleKey);
    return () => document.removeEventListener("keydown", handleKey);
  }, [drawer]);
  useEffect(() => {
    if (!accountMenuOpen) return;
    function onPointerDown(event: PointerEvent) {
      if (event.target instanceof Node && !accountMenuRef.current?.contains(event.target)) setAccountMenuOpen(false);
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") { setAccountMenuOpen(false); accountMenuTriggerRef.current?.focus(); }
    }
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => { document.removeEventListener("pointerdown", onPointerDown); document.removeEventListener("keydown", onKeyDown); };
  }, [accountMenuOpen]);
  useEffect(() => {
    if (preferences.data?.theme) {
      document.documentElement.dataset.theme = preferences.data.theme === "dark" ? "dark" : "light";
      try { localStorage.setItem("image-automl-theme", preferences.data.theme); window.dispatchEvent(new Event("image-automl-theme-change")); } catch { /* Storage can be unavailable. */ }
    }
    if (preferences.data?.reduced_motion) document.documentElement.dataset.reducedMotion = "true";
    else delete document.documentElement.dataset.reducedMotion;
    window.dispatchEvent(new Event("image-automl-reduced-motion-change"));
    return () => { delete document.documentElement.dataset.reducedMotion; };
  }, [preferences.data?.theme, preferences.data?.reduced_motion]);
  const name = initialProfile?.full_name.trim() || email.split("@")[0];
  const initials = name.split(/\s+/).slice(0, 2).map((part) => part[0]?.toUpperCase()).join("") || "U";
  const crumbs = path.replace(/^\/dashboard\/?/, "").split("/").filter(Boolean);
  async function toggleCollapse() {
    if (preferenceSaving) return;
    const next = !collapsed; setCollapsedOverride(next);
    setPreferenceError(false);
    if (!preferences.data) { setPreferenceError(true); return; }
    setPreferenceSaving(true);
    try {
      const saved = await dashboardRequest<Preferences>("preferences", { method: "PATCH", body: { sidebar_collapsed: next } });
      queryClient.setQueryData<Preferences>(["preferences"], (current) => current ? { ...current, sidebar_collapsed: next, updated_at: saved.updated_at } : saved);
      setCollapsedOverride(null);
    } catch { setCollapsedOverride(null); setPreferenceError(true); }
    finally { setPreferenceSaving(false); }
  }
  if (identityChanged) return <div className="app-state" role="status">Updating your account session…</div>;
  return <div className={`app-layout${collapsed ? " app-layout-collapsed" : ""}`}>
    <NotificationToasts />
    {drawer && <button type="button" className="app-drawer-backdrop" aria-label="Close navigation" onClick={() => setDrawer(false)} />}
    <aside ref={sidebarRef} className={`app-sidebar${drawer ? " app-sidebar-open" : ""}`} aria-label="Application sidebar" aria-modal={drawer ? "true" : undefined} role={drawer ? "dialog" : undefined}>
      <div className="app-sidebar-brand"><Link href="/dashboard" onClick={() => setDrawer(false)} aria-label="CLASVIORA AI dashboard"><BrandLogo collapsed={collapsed} /></Link>
        <button ref={closeRef} type="button" className="app-mobile-close" onClick={() => setDrawer(false)} aria-label="Close navigation"><X size={20} /></button></div>
      <nav aria-label="Application navigation">{nav.map(({ href, label, icon: Icon }) => {
        const active = href === "/dashboard" ? path === href :
          href === "/dashboard/projects" && path.startsWith("/dashboard/projects/new") ? false :
          path === href || path.startsWith(`${href}/`);
        return <Link key={href} href={href} title={collapsed ? label : undefined} aria-current={active ? "page" : undefined}
          onClick={() => setDrawer(false)}><Icon size={19} aria-hidden="true" /><span>{label}</span></Link>;
      })}
      {initialProfile?.role === "admin" && <Link href="/dashboard/admin" aria-current={path.startsWith("/dashboard/admin") ? "page" : undefined} onClick={() => setDrawer(false)}><Shield size={19} aria-hidden="true" /><span>Admin</span></Link>}
      </nav>
      <button type="button" className="app-collapse" onClick={toggleCollapse} disabled={preferenceSaving} aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"} aria-expanded={!collapsed}>
        {collapsed ? <ChevronRight size={18} /> : <ChevronLeft size={18} />}<span>{collapsed ? "Expand" : "Collapse"}</span>
      </button>
      {preferences.isError && <p className="app-sidebar-note" role="status">Sidebar preference could not be loaded.</p>}
    </aside>
    <div className="app-main-wrap" inert={drawer}>
      <header className="app-topbar"><button ref={menuRef} type="button" className="app-menu-button" onClick={() => setDrawer(true)} aria-label="Open navigation" aria-expanded={drawer}><Menu size={21} /></button>
        <nav aria-label="Breadcrumb" className="app-breadcrumb"><Link href="/dashboard">Dashboard</Link>{crumbs.map((crumb, index) => <span key={`${crumb}-${index}`}> / {decodeURIComponent(crumb).replaceAll("-", " ")}</span>)}</nav>
        <div className="app-top-actions"><DashboardTheme />{offline ? <span className="app-muted" role="status">Offline — saved data may be stale</span> : null}<NotificationBell />
          <div className="app-avatar-menu" ref={accountMenuRef}><button ref={accountMenuTriggerRef} className="app-avatar-trigger" type="button" aria-label="Account menu" aria-expanded={accountMenuOpen} aria-controls="account-menu" title={email} onClick={() => setAccountMenuOpen((value) => !value)}><span aria-hidden="true">{initials}</span></button>
            {accountMenuOpen && <div id="account-menu"><p>{name}<small>{email}</small></p><Link href="/dashboard/profile" onClick={() => setAccountMenuOpen(false)}><UserRound size={17} /> Profile</Link><Link href="/dashboard/settings" onClick={() => setAccountMenuOpen(false)}><Settings size={17} /> Settings</Link><DashboardLogout /></div>}
          </div></div></header>
      <main id="main-content" className="app-content">{preferenceError && <p className="app-state" role="alert">Sidebar preference could not be saved. Try again.</p>}{children}</main>
    </div>
  </div>;
}

export function DashboardShell(props: ShellProps) {
  const [queryClient] = useState(() => new QueryClient({ defaultOptions: { queries: { staleTime: 15_000, gcTime: 60_000, refetchOnWindowFocus: true } } }));
  return <QueryClientProvider client={queryClient}><DashboardChrome {...props} /></QueryClientProvider>;
}
