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

  return (
    <label className="theme-control">
      {theme === "dark" ? <Moon size={16} aria-hidden="true" /> : <Sun size={16} aria-hidden="true" />}
      <span className="sr-only">Color theme</span>
      <select aria-label="Color theme" value={theme} onChange={(event) => changeTheme(event.target.value as Theme)}>
        <option value="light">Light</option>
        <option value="dark">Dark</option>
        <option value="system">System</option>
      </select>
    </label>
  );
}
