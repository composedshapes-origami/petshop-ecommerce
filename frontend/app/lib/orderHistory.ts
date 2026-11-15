/** P10 order history: status tabs and the timeline, kept pure so they can be tested. */
import type { CheckoutListOrdersParams, CustomerOrderRead } from "~/api/generated/api";

export type OrderGroup = NonNullable<CheckoutListOrdersParams["group"]>;

export const ORDER_GROUPS: readonly OrderGroup[] = [
  "all",
  "unpaid",
  "processing",
  "shipped",
  "done",
  "cancelled",
] as const;

/** `?status=` → a known tab; anything else is "all". */
export function parseGroup(value: string | null): OrderGroup {
  return ORDER_GROUPS.includes(value as OrderGroup) ? (value as OrderGroup) : "all";
}

/** `?hal=` → a page number ≥ 1. */
export function parsePage(value: string | null): number {
  const n = Number(value);
  return Number.isInteger(n) && n >= 1 ? n : 1;
}

type Status = CustomerOrderRead["status"];

/** The happy path every order walks (R18). */
export const MAIN_PATH: readonly Status[] = [
  "pending_payment",
  "paid",
  "processing",
  "shipped",
  "delivered",
  "completed",
];
const ENDINGS = new Set<Status>(["cancelled", "expired", "refunded"]);

export interface Step {
  status: Status;
  at: string | null;
  state: "done" | "current" | "todo";
}

/**
 * The timeline on the order page. Walks the happy path up to where the order is;
 * an order that ended early (cancelled, expired, refunded) shows the steps it
 * actually reached, then how it ended. Times come from the server's status log.
 */
export function timelineSteps(
  order: Pick<CustomerOrderRead, "status" | "timeline" | "created_at">,
): Step[] {
  const at = new Map<Status, string>();
  for (const e of order.timeline ?? []) if (!at.has(e.to_status)) at.set(e.to_status, e.created_at);
  if (!at.has("pending_payment")) at.set("pending_payment", order.created_at);

  if (ENDINGS.has(order.status)) {
    const reached = MAIN_PATH.filter((s) => at.has(s));
    return [
      ...reached.map((s): Step => ({ status: s, at: at.get(s) ?? null, state: "done" })),
      { status: order.status, at: at.get(order.status) ?? null, state: "current" },
    ];
  }
  const here = MAIN_PATH.indexOf(order.status);
  return MAIN_PATH.map((s, i): Step => {
    const state = i < here ? "done" : i === here ? "current" : "todo";
    return { status: s, at: state === "todo" ? null : (at.get(s) ?? null), state };
  });
}
