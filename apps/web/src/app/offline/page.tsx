import { Illustration } from "@/components/illustration";

export default function OfflinePage() {
  return <main id="main-content" className="content-page"><Illustration className="state-illustration" src="/illustrations/no-internet-connection.svg" alt="" /><h1>You are offline</h1><p>Reconnect to continue. Private dashboard and account data is never served from the offline cache.</p></main>;
}
