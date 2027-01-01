import { useSyncExternalStore } from "react";

export type ThemeChoice = "system" | "light" | "dark";

const STORAGE_KEY = "rim-theme";
const listeners = new Set<() => void>();

export function readThemeChoice(storage: Pick<Storage, "getItem">): ThemeChoice {
  try {
    const saved = storage.getItem(STORAGE_KEY);
    return saved === "dark" || saved === "system" ? saved : "light";
  } catch {
    return "light";
  }
}

export function resolveTheme(choice: ThemeChoice, deviceIsDark: boolean): "light" | "dark" {
  if (choice !== "system") return choice;
  return deviceIsDark ? "dark" : "light";
}

export function applyTheme(
  root: { dataset: Record<string, string | undefined> },
  choice: ThemeChoice,
  deviceIsDark: boolean,
): void {
  root.dataset.theme = resolveTheme(choice, deviceIsDark);
}

let current: ThemeChoice = "light";

function update() {
  applyTheme(document.documentElement, current, deviceDark().matches);
  listeners.forEach((listener) => listener());
}

function deviceDark() {
  return window.matchMedia("(prefers-color-scheme: dark)");
}

/** Apply the saved theme. Call once, before the first render, so every page starts in it. */
export function startTheme(): void {
  try {
    current = readThemeChoice(window.localStorage);
  } catch {
    current = "light";
  }
  deviceDark().addEventListener("change", update);
  update();
}

export function setThemeChoice(choice: ThemeChoice): void {
  current = choice;
  try {
    window.localStorage.setItem(STORAGE_KEY, choice);
  } catch {
    // Storage is blocked: the choice still applies until the page is closed.
  }
  update();
}

export function useThemeChoice(): ThemeChoice {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    () => current,
  );
}
