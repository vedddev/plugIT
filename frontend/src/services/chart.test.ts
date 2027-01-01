import { describe, expect, it } from "vitest";
import { niceScale, smoothPath } from "./chart";

describe("niceScale", () => {
  it("fits small costs instead of stretching the axis to 1", () => {
    const scale = niceScale(0.0042);
    expect(scale.max).toBeGreaterThanOrEqual(0.0042);
    expect(scale.max).toBeLessThan(0.0085);
  });

  it("uses round steps from zero", () => {
    expect(niceScale(58).ticks).toEqual([0, 20, 40, 60]);
  });

  it("keeps whole steps for counts", () => {
    expect(niceScale(1, true).ticks).toEqual([0, 1]);
  });

  it("still draws an axis when every value is zero", () => {
    expect(niceScale(0).max).toBeGreaterThan(0);
  });
});

describe("smoothPath", () => {
  it("passes through every point without rising above or below the data", () => {
    const path = smoothPath([{ x: 0, y: 10 }, { x: 10, y: 0 }, { x: 20, y: 0 }, { x: 30, y: 10 }]);
    const numbers = (path.match(/-?[\d.]+/g) ?? []).map(Number);
    const ys = numbers.filter((_, index) => index % 2 === 1);
    expect(path.startsWith("M0 10")).toBe(true);
    expect(path.endsWith("30 10")).toBe(true);
    expect(Math.min(...ys)).toBe(0);
    expect(Math.max(...ys)).toBe(10);
  });

  it("is empty without points", () => {
    expect(smoothPath([])).toBe("");
  });
});
