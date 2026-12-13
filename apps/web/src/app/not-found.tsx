import Link from "next/link";

export default function NotFoundPage() {
  return <main id="main-content" className="container route-state"><h1>Page not found</h1><p>This route is not part of the public preview.</p><Link className="ui-button ui-button-primary" href="/">Return home</Link></main>;
}
