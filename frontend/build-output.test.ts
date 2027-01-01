import { resolve } from "node:path";
import { resolveConfig } from "vite";
import { expect, it } from "vitest";

it("builds into dist, never over the source index.html", async () => {
  const config = await resolveConfig({ root: __dirname, configFile: resolve(__dirname, "vite.config.ts") }, "build");
  expect(resolve(config.root, config.build.outDir)).toBe(resolve(__dirname, "dist"));
});
