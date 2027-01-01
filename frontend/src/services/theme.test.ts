import { describe, expect, it } from "vitest";
import { applyTheme, readThemeChoice, resolveTheme } from "./theme";

const storage = (value: string | null) => ({ getItem: () => value });

describe("theme", () => {
  it("restores the saved choice", () => {
    expect(readThemeChoice(storage("light"))).toBe("light");
    expect(readThemeChoice(storage("dark"))).toBe("dark");
    expect(readThemeChoice(storage("system"))).toBe("system");
  });

  it("starts light when nothing valid is saved", () => {
    expect(readThemeChoice(storage(null))).toBe("light");
    expect(readThemeChoice(storage("purple"))).toBe("light");
  });

  it("starts light when storage is blocked", () => {
    const blocked = { getItem: () => { throw new Error("blocked"); } };
    expect(readThemeChoice(blocked)).toBe("light");
  });

  it("resolves the device setting only for the system choice", () => {
    expect(resolveTheme("system", true)).toBe("dark");
    expect(resolveTheme("system", false)).toBe("light");
    expect(resolveTheme("light", true)).toBe("light");
  });

  it("marks the page with the resolved theme", () => {
    const root = { dataset: {} as Record<string, string | undefined> };
    applyTheme(root, "system", true);
    expect(root.dataset.theme).toBe("dark");
  });
});
