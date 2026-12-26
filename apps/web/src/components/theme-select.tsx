"use client";

import { useEffect, useSyncExternalStore } from "react";
import { Moon, Sun } from "lucide-react";

type Theme = "light" | "dark" | "system";
const key = "image-automl-theme";
let fallbackTheme: Theme = "light";
let storageUnavailable = false;

function applyTheme(theme: Theme) {
  if (theme === "system") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = theme;
}

const changeEvent = "image-automl-theme-change";

function readTheme(): Theme {
  if (storageUnavailable) return fallbackTheme;
  try {
    const stored = localStorage.getItem(key);
    return stored === "dark" || stored === "system" ? stored : "light";
  } catch {
    // Browser privacy settings can block storage; keep the selection usable in this tab.
    storageUnavailable = true;
    return fallbackTheme;
  }
}

function subscribe(onChange: () => void) {
  window.addEventListener("storage", onChange);
  // The storage event only reaches other tabs, so notify this tab explicitly.
  window.addEventListener(changeEvent, onChange);
  return () => {
    window.removeEventListener("storage", onChange);
    window.removeEventListener(changeEvent, onChange);
  };
}

function serverTheme(): Theme {
  return "light";
}

export function ThemeSelect() {
  const theme = useSyncExternalStore(subscribe, readTheme, serverTheme);

  useEffect(() => {
    const update = () => applyTheme(theme);
    update();
    return undefined;
  }, [theme]);

  function changeTheme(next: Theme) {
    fallbackTheme = next;
    try {
      localStorage.setItem(key, next);
      storageUnavailable = false;
    } catch {
      // A readable stale value must not override this tab's new selection.
      storageUnavailable = true;
    }
    window.dispatchEvent(new Event(changeEvent));
    applyTheme(next);
  }

  const dark = theme === "dark";
  return <button className={`theme-switch${dark ? " is-dark" : ""}`} type="button" role="switch"
    aria-label="Dark mode" aria-checked={dark} onClick={() => changeTheme(dark ? "light" : "dark")}>
    <span className="theme-switch-scenery" aria-hidden="true">
      <span className="theme-sun" /><span className="theme-moon"><Moon size={23} fill="currentColor" strokeWidth={1.5} /></span>
      <span className="theme-mountain theme-mountain-back" /><span className="theme-mountain theme-mountain-front" />
    </span>
    <span className="theme-switch-thumb" aria-hidden="true">{dark ? <Moon size={25} fill="currentColor" /> : <Sun size={25} fill="currentColor" />}</span>
    <span className="sr-only">{dark ? "Switch to light mode" : "Switch to dark mode"}</span>
  </button>;
}
