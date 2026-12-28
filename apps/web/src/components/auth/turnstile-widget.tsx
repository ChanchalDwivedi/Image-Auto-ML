"use client";

import { useEffect, useRef, useState } from "react";

type TurnstileApi = {
  render: (container: HTMLElement, options: {
    sitekey: string;
    callback: (token: string) => void;
    "expired-callback": () => void;
    "error-callback": () => void;
    theme: "auto";
    "refresh-expired": "auto";
  }) => string;
  reset: (widgetId?: string) => void;
  remove: (widgetId: string) => void;
};

declare global {
  interface Window { turnstile?: TurnstileApi }
}

let turnstileScript: Promise<void> | null = null;

function loadTurnstile(): Promise<void> {
  if (window.turnstile) return Promise.resolve();
  if (turnstileScript) return turnstileScript;
  const pending = new Promise<void>((resolve, reject) => {
    const existing = document.querySelector<HTMLScriptElement>('script[data-turnstile-script="true"]');
    const script = existing ?? document.createElement("script");
    const loaded = () => window.turnstile ? resolve() : reject(new Error("Turnstile did not initialize"));
    const failed = () => reject(new Error("Turnstile could not load"));
    script.addEventListener("load", loaded, { once: true });
    script.addEventListener("error", failed, { once: true });
    if (!existing) {
      script.src = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
      script.async = true;
      script.defer = true;
      script.dataset.turnstileScript = "true";
      document.head.append(script);
    }
    // A shared script can finish before this component attaches listeners.
    if (window.turnstile) resolve();
  }).catch((error: unknown) => {
    document.querySelector('script[data-turnstile-script="true"]')?.remove();
    turnstileScript = null;
    throw error;
  });
  turnstileScript = pending;
  return pending;
}

export function TurnstileWidget({ resetKey, onToken }: { resetKey: number; onToken: (token: string | null) => void }) {
  const container = useRef<HTMLDivElement>(null);
  const widgetId = useRef<string | null>(null);
  const onTokenRef = useRef(onToken);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  const [retryKey, setRetryKey] = useState(0);
  const siteKey = process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY;

  useEffect(() => { onTokenRef.current = onToken; }, [onToken]);

  useEffect(() => {
    let active = true;
    widgetId.current = null;
    onTokenRef.current(null);
    if (!siteKey || !container.current) {
      setState("error");
      return;
    }
    setState("loading");
    void loadTurnstile().then(() => {
      if (!active || !container.current || !window.turnstile) return;
      widgetId.current = window.turnstile.render(container.current, {
        sitekey: siteKey,
        theme: "auto",
        "refresh-expired": "auto",
        callback(token) { if (active) { onTokenRef.current(token); setState("ready"); } },
        "expired-callback"() { if (active) { onTokenRef.current(null); setState("ready"); } },
        "error-callback"() { if (active) { onTokenRef.current(null); setState("error"); } },
      });
      setState("ready");
    }).catch(() => { if (active) { onTokenRef.current(null); setState("error"); } });
    return () => {
      active = false;
      if (widgetId.current && window.turnstile) window.turnstile.remove(widgetId.current);
      widgetId.current = null;
    };
  }, [resetKey, retryKey, siteKey]);

  function retry() {
    if (widgetId.current && window.turnstile) {
      onTokenRef.current(null);
      setState("ready");
      window.turnstile.reset(widgetId.current);
    } else {
      turnstileScript = null;
      setState("loading");
      onTokenRef.current(null);
      setRetryKey((key) => key + 1);
    }
  }

  return <div className="auth-captcha" aria-label="Bot verification">
    <div ref={container} />
    {state === "loading" && <p className="auth-captcha-status" role="status">Loading security check…</p>}
    {state === "error" && <div className="auth-captcha-error" role="alert"><span>Security check is unavailable. Retry or reload this page.</span><button type="button" onClick={retry}>Retry verification</button></div>}
  </div>;
}
