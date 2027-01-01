import { describe, expect, it } from "vitest";
import { formatDay } from "./format";

describe("formatDay", () => {
  it("keeps the calendar day in every time zone", () => {
    const expected = new Date(2026, 11, 30).toLocaleDateString(undefined, { day: "numeric", month: "short" });
    expect(formatDay("2026-12-30")).toBe(expected);
  });

  it("shows anything else unchanged", () => {
    expect(formatDay("14:00")).toBe("14:00");
  });
});
