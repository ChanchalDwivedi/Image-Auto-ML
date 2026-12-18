import { Illustration } from "@/components/illustration";

export default function DashboardLoading() {
  return <main id="main-content" className="dashboard-page"><div className="container dashboard-shell" role="status"><Illustration className="state-illustration" src="/illustrations/preparing-dashboard.svg" alt="" /><h1>Loading your account…</h1><p>Checking your session and profile.</p></div></main>;
}
