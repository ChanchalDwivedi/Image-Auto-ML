"use client";

export default function ErrorPage({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return <main id="main-content" className="container route-state" role="alert"><h1>We could not load this page.</h1><p>Please try again. If the problem continues, return to the home page.</p><button className="ui-button ui-button-primary" type="button" onClick={reset}>Try again</button></main>;
}
