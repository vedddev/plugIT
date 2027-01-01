import { describe, expect, it } from "vitest";
import { compareProviders, providerColor, providerLabel, providerShares } from "./providers";

describe("providers", () => {
  it("writes known names the way the companies do", () => {
    expect(providerLabel("openai")).toBe("OpenAI");
    expect(providerLabel("acme")).toBe("Acme");
  });

  it("gives each known provider its own colour and the rest a neutral one", () => {
    const colors = ["groq", "gemini", "openai", "anthropic", "acme"].map(providerColor);
    expect(new Set(colors).size).toBe(5);
    expect(providerColor("other")).toBe(providerColor("acme"));
  });

  it("keeps a fixed order, so colours do not move when traffic changes", () => {
    const shares = providerShares([
      { name: "openai", requests: 30 },
      { name: "groq", requests: 10 },
    ]);
    expect(shares.map((item) => item.name)).toEqual(["groq", "openai"]);
    expect(shares.map((item) => item.share)).toEqual([0.25, 0.75]);
  });

  it("sorts known providers first, then the rest by name", () => {
    expect(["zeta", "openai", "acme", "groq"].sort(compareProviders)).toEqual(["groq", "openai", "acme", "zeta"]);
  });

  it("leaves out providers without requests", () => {
    expect(providerShares([{ name: "groq", requests: 0 }])).toEqual([]);
  });
});
