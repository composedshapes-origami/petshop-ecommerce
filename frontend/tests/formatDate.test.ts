import { describe, expect, it } from "vitest";

import { formatDate } from "~/lib/formatDate";

describe("formatDate", () => {
  it("shows an Indonesian date in WIB", () => {
    expect(formatDate("2026-11-24T08:00:00Z")).toBe("24 November 2026");
  });
  it("uses WIB, not UTC, around midnight", () => {
    // 20:00 UTC on the 24th is already the 25th in Jakarta.
    expect(formatDate("2026-11-24T20:00:00Z")).toBe("25 November 2026");
  });
  it("gives nothing for a bad date", () => {
    expect(formatDate("nope")).toBe("");
  });
});
