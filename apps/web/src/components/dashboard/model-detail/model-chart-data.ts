import type { ModelDetailData } from "./types";

type History = ModelDetailData["history"];

export function architecturesForGraphTabs(selected: string[], history: History): string[] {
  const selectedArchitectures = Array.from(new Set(selected.filter(Boolean)));
  if (selectedArchitectures.length) return selectedArchitectures;
  return Array.from(new Set(history.flatMap((row) => row.architecture ? [row.architecture] : [])));
}

export function historyForGraphTab(history: History, architecture: string): History {
  const matched = history.filter((row) => row.architecture === architecture);
  if (matched.length) return matched;
  return history.some((row) => row.architecture) ? [] : history;
}
