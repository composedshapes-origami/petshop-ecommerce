import { api } from "~/api/client";
import type {
  AdminCustomersListParams,
  AdminOrdersListParams,
  AdminPaymentsListNotificationsParams,
  AdminPaymentsListParams,
  AdminVouchersListParams,
  CancelBody,
  RefundBody,
  ShipBody,
  StatusChange,
  VoucherCreate,
  VoucherUpdate,
} from "~/api/generated/api";
import { clean } from "~/lib/admin/filters";

import { adminKey, useAdminMutation, useAdminQuery } from "./common";

export const salesKeys = {
  orders: () => adminKey("orders"),
  order: (id: string) => adminKey("orders", "detail", id),
  payments: () => adminKey("payments"),
  customers: () => adminKey("customers"),
  vouchers: () => adminKey("vouchers"),
};

// ---------------------------------------------------------------- orders (A4)

export const useOrders = (f: AdminOrdersListParams) =>
  useAdminQuery([...salesKeys.orders(), "list", f], () =>
    api.adminOrders.adminOrdersList(clean(f)),
  );

export const useOrder = (id: string) =>
  useAdminQuery(salesKeys.order(id), () => api.adminOrders.adminOrdersGet({ orderId: id }));

const orderWrites = (id: string) => ({
  invalidate: [
    salesKeys.order(id),
    [...salesKeys.orders(), "list"],
    adminKey("inventory"),
    adminKey("reports"),
  ],
});

export const useSetOrderStatus = (id: string) =>
  useAdminMutation((b: StatusChange) => api.adminOrders.adminOrdersSetStatus({ orderId: id }, b), {
    ...orderWrites(id),
    ok: "Status pesanan diperbarui.",
  });

export const useShipOrder = (id: string) =>
  useAdminMutation((b: ShipBody) => api.adminOrders.adminOrdersShip({ orderId: id }, b), {
    fieldErrors: true,
    ...orderWrites(id),
    ok: "Pesanan ditandai dikirim.",
  });

export const useUpdateResi = (id: string) =>
  useAdminMutation((b: ShipBody) => api.adminOrders.adminOrdersUpdateResi({ orderId: id }, b), {
    fieldErrors: true,
    ...orderWrites(id),
    ok: "Resi diperbarui.",
  });

export const useCancelOrder = (id: string) =>
  useAdminMutation((b: CancelBody) => api.adminOrders.adminOrdersCancel({ orderId: id }, b), {
    fieldErrors: true,
    ...orderWrites(id),
    ok: "Pesanan dibatalkan. Stok dikembalikan.",
  });

export const useRefundOrder = (id: string) =>
  useAdminMutation((b: RefundBody) => api.adminOrders.adminOrdersRefund({ orderId: id }, b), {
    fieldErrors: true,
    ...orderWrites(id),
    ok: "Pesanan ditandai refund.",
  });

export const useAdminNote = (id: string) =>
  useAdminMutation(
    (admin_note: string) =>
      api.adminOrders.adminOrdersSetAdminNote({ orderId: id }, { admin_note }),
    {
      fieldErrors: true,
      ...orderWrites(id),
      ok: "Catatan disimpan.",
    },
  );

// ---------------------------------------------------------------- payments (A5)

export const usePayments = (f: AdminPaymentsListParams) =>
  useAdminQuery([...salesKeys.payments(), "list", f], () =>
    api.adminPayments.adminPaymentsList(clean(f)),
  );

export const usePayment = (id: string) =>
  useAdminQuery([...salesKeys.payments(), "detail", id], () =>
    api.adminPayments.adminPaymentsGet({ paymentId: id }),
  );

export const useNotifications = (f: AdminPaymentsListNotificationsParams) =>
  useAdminQuery([...salesKeys.payments(), "notifications", f], () =>
    api.adminPayments.adminPaymentsListNotifications(clean(f)),
  );

// ---------------------------------------------------------------- customers (A6)

export const useCustomers = (f: AdminCustomersListParams) =>
  useAdminQuery([...salesKeys.customers(), "list", f], () =>
    api.adminCustomers.adminCustomersList(clean(f)),
  );

export const useCustomer = (id: string) =>
  useAdminQuery([...salesKeys.customers(), "detail", id], () =>
    api.adminCustomers.adminCustomersGet({ userId: id }),
  );

// ---------------------------------------------------------------- vouchers (A7)

export const useVouchers = (f: AdminVouchersListParams) =>
  useAdminQuery([...salesKeys.vouchers(), "list", f], () =>
    api.adminVouchers.adminVouchersList(clean(f)),
  );

export const useVoucher = (id: string | undefined) =>
  useAdminQuery(
    [...salesKeys.vouchers(), "detail", id],
    () => api.adminVouchers.adminVouchersGet({ voucherId: id ?? "" }),
    !!id,
  );

export const useVoucherStats = (id: string) =>
  useAdminQuery([...salesKeys.vouchers(), "stats", id], () =>
    api.adminVouchers.adminVouchersGetStats({ voucherId: id }),
  );

const voucherWrites = { invalidate: [salesKeys.vouchers()] };

export const useCreateVoucher = () =>
  useAdminMutation((b: VoucherCreate) => api.adminVouchers.adminVouchersCreate(b), {
    fieldErrors: true,
    ...voucherWrites,
    ok: "Voucher dibuat.",
  });

export const useUpdateVoucher = (id: string) =>
  useAdminMutation(
    (b: VoucherUpdate) => api.adminVouchers.adminVouchersUpdate({ voucherId: id }, b),
    { fieldErrors: true, ...voucherWrites },
  );

export const useSetVoucherActive = () =>
  useAdminMutation(
    ({ id, is_active }: { id: string; is_active: boolean }) =>
      api.adminVouchers.adminVouchersSetActive({ voucherId: id }, { is_active }),
    voucherWrites,
  );

export const useDeleteVoucher = () =>
  useAdminMutation((id: string) => api.adminVouchers.adminVouchersDelete({ voucherId: id }), {
    ...voucherWrites,
    ok: "Voucher dihapus.",
  });
