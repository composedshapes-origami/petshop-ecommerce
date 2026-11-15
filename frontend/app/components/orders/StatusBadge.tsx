import type { CustomerOrderRead } from "~/api/generated/api";
import { t } from "~/i18n/id";

const TONE: Record<CustomerOrderRead["status"], string> = {
  pending_payment: "bg-sun-400 text-navy-900",
  paid: "bg-sky-100 text-navy-900",
  processing: "bg-sky-100 text-navy-900",
  shipped: "bg-sky-100 text-navy-900",
  delivered: "bg-green-100 text-green-900",
  completed: "bg-green-100 text-green-900",
  cancelled: "bg-navy-900/10 text-navy-700",
  expired: "bg-navy-900/10 text-navy-700",
  refunded: "bg-red-100 text-red-900",
};

/** The order's status as the server says it (R18). */
export function StatusBadge({ status }: { status: CustomerOrderRead["status"] }) {
  return (
    <span
      data-testid="order-status"
      className={`inline-flex rounded-full px-3 py-1 text-sm font-semibold ${TONE[status]}`}
    >
      {t.payment.statuses[status]}
    </span>
  );
}
