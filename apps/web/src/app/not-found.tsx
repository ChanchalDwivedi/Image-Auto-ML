import Link from "next/link";
import { Illustration } from "@/components/illustration";

export default function NotFoundPage() {
  return <main id="main-content" className="container route-state"><Illustration className="state-illustration" src="/illustrations/404-page-not-found.svg" alt="" /><h1>Page not found</h1><p>This route is not part of the public preview.</p><Link className="ui-button ui-button-primary" href="/">Return home</Link></main>;
}
