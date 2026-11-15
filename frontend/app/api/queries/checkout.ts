import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { useSession } from "~/stores/session";

import { api } from "../client";
import type { AddressIn, CheckoutIn, QuoteIn, SimulatePaymentIn } from "../generated/api";
import type { OrderGroup } from "~/lib/orderHistory";

import { cartKeys } from "./cart";

export const checkoutKeys = {
  areas: (level: string, parent: string | null) => ["areas", level, parent] as const,
  addresses: () => ["addresses"] as const,
  shipping: (districtId: string) => ["checkout", "shipping", districtId] as const,
  quote: (q: QuoteIn) => ["checkout", "quote", q] as const,
  order: (id: string) => ["orders", id] as const,
  history: (group: string, page: number) => ["orders", "history", group, page] as const,
};

const DAY = 24 * 60 * 60 * 1000;

/** KiriminAja coverage (D10): province → city → district. Public and slow-changing. */
export function useProvinces() {
  return useQuery({
    queryKey: checkoutKeys.areas("provinces", null),
    queryFn: () => api.shipping.shippingProvinces(),
    staleTime: DAY,
  });
}

export function useCities(provinceId: string) {
  return useQuery({
    queryKey: checkoutKeys.areas("cities", provinceId),
    queryFn: () => api.shipping.shippingCities({ provinceId }),
    enabled: provinceId !== "",
    staleTime: DAY,
  });
}

export function useDistricts(cityId: string) {
  return useQuery({
    queryKey: checkoutKeys.areas("districts", cityId),
    queryFn: () => api.shipping.shippingDistricts({ cityId }),
    enabled: cityId !== "",
    staleTime: DAY,
  });
}

function useAuthed() {
  return useSession((s) => s.status === "authenticated");
}

export function useAddresses() {
  return useQuery({
    queryKey: checkoutKeys.addresses(),
    queryFn: () => api.addresses.addressesList(),
    enabled: useAuthed(),
  });
}

export function useCreateAddress() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: AddressIn) => api.addresses.addressesCreate(body),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: checkoutKeys.addresses() }),
  });
}

/** Tiers for the server cart to a district (R16). */
export function useShippingOptions(districtId: string, cartWeight: number) {
  return useQuery({
    queryKey: [...checkoutKeys.shipping(districtId), cartWeight],
    queryFn: () => api.checkout.checkoutShippingOptions({ district_id: districtId }),
    enabled: useAuthed() && districtId !== "",
    retry: false,
  });
}

/** The summary box. Re-asked whenever a choice changes; the server does all the maths. */
export function useQuote(q: QuoteIn, enabled: boolean) {
  return useQuery({
    queryKey: checkoutKeys.quote(q),
    queryFn: () => api.checkout.checkoutQuote(q),
    enabled: useAuthed() && enabled,
    placeholderData: keepPreviousData,
    retry: false,
  });
}

export function usePlaceOrder() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: CheckoutIn) => api.checkout.checkoutPlaceOrder(body),
    onSuccess: (res) => {
      queryClient.setQueryData(checkoutKeys.order(res.order.id), res.order);
      void queryClient.invalidateQueries({ queryKey: cartKeys.all });
      void queryClient.invalidateQueries({ queryKey: checkoutKeys.addresses() });
    },
  });
}

const OPEN = new Set(["pending_payment"]);

/** The order as the server sees it. Polls while it waits for payment: only the webhook decides. */
export function useOrder(orderId: string) {
  return useQuery({
    queryKey: checkoutKeys.order(orderId),
    queryFn: () => api.checkout.checkoutGetOrder({ orderId }),
    enabled: useAuthed(),
    refetchInterval: (q) => (q.state.data && OPEN.has(q.state.data.status) ? 5_000 : false),
    retry: false,
  });
}

/** The Snap token for a pending order. The server also re-checks Midtrans (a lost
 * notification can't leave a paid order waiting), so refresh the order after. */
export function usePaymentSession() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (orderId: string) => api.checkout.checkoutPayment({ orderId }),
    onSuccess: (_s, orderId) =>
      queryClient.invalidateQueries({ queryKey: checkoutKeys.order(orderId) }),
  });
}

export const HISTORY_PAGE_SIZE = 10;

/** My orders for one tab and page (P10). The server settles overdue unpaid ones first. */
export function useOrderHistory(group: OrderGroup, page: number) {
  return useQuery({
    queryKey: checkoutKeys.history(group, page),
    queryFn: () => api.checkout.checkoutListOrders({ group, page, page_size: HISTORY_PAGE_SIZE }),
    enabled: useAuthed(),
    placeholderData: keepPreviousData,
  });
}

/** Local runs only (PAYMENT_GATEWAY=fake). */
export function useSimulatePayment(orderId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: SimulatePaymentIn) =>
      api.payments.paymentsSimulatePayment({ orderId }, body),
    onSuccess: (order) => queryClient.setQueryData(checkoutKeys.order(orderId), order),
  });
}
