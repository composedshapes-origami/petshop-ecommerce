import { describe, expect, it } from "vitest";

import type { CustomerOrderRead } from "~/api/generated/api";
import { t } from "~/i18n/id";
import { parseGroup, parsePage, timelineSteps } from "~/lib/orderHistory";

type Status = CustomerOrderRead["status"];
const at = (h: number) => `2026-11-15T0${h}:00:00Z`;
const order = (status: Status, steps: Status[]) => ({
  status,
  created_at: at(0),
  timeline: steps.map((s, i) => ({ to_status: s, created_at: at(i) })),
});

describe("order history tabs (P10)", () => {
  it("only accepts known tabs and real page numbers", () => {
    expect(parseGroup("shipped")).toBe("shipped");
    expect(parseGroup("nope")).toBe("all");
    expect(parseGroup(null)).toBe("all");
    expect(parsePage("3")).toBe(3);
    expect(parsePage("0")).toBe(1);
    expect(parsePage("abc")).toBe(1);
    expect(parsePage(null)).toBe(1);
  });

  it("joins the first item with how many more there are", () => {
    expect(t.orders.items("Snack Ayam", 0, 2)).toBe("Snack Ayam · 2 barang");
    expect(t.orders.items("Snack Ayam", 2, 5)).toBe("Snack Ayam +2 produk lain · 5 barang");
  });
});

describe("order timeline (R18)", () => {
  it("walks the happy path up to the current status", () => {
    const steps = timelineSteps(
      order("shipped", ["pending_payment", "paid", "processing", "shipped"]),
    );
    expect(steps.map((s) => s.state)).toEqual(["done", "done", "done", "current", "todo", "todo"]);
    expect(steps[3]?.at).toBe(at(3));
    expect(steps[4]?.at).toBeNull();
  });

  it("falls back to the order date for the first step", () => {
    const [first] = timelineSteps(order("pending_payment", []));
    expect(first).toEqual({ status: "pending_payment", at: at(0), state: "current" });
  });

  it("an order that ended early shows what it reached, then how it ended", () => {
    const expired = timelineSteps(order("expired", ["pending_payment", "expired"]));
    expect(expired.map((s) => [s.status, s.state])).toEqual([
      ["pending_payment", "done"],
      ["expired", "current"],
    ]);
    const refunded = timelineSteps(order("refunded", ["pending_payment", "paid", "refunded"]));
    expect(refunded.map((s) => s.status)).toEqual(["pending_payment", "paid", "refunded"]);
  });
});
