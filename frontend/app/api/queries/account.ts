import { useMutation, useQueryClient } from "@tanstack/react-query";

import { api } from "../client";
import type { AddressIn, MeRead } from "../generated/api";
import { authKeys } from "./auth";
import { checkoutKeys } from "./checkout";

/** P9: every change puts the server's answer straight into the cached `me`. */
function useSetMe() {
  const queryClient = useQueryClient();
  return (me: MeRead) => queryClient.setQueryData<MeRead>(authKeys.me(), me);
}

export function useUpdateProfile() {
  const setMe = useSetMe();
  return useMutation({
    mutationFn: (body: { name: string; phone: string }) => api.account.accountUpdateProfile(body),
    onSuccess: setMe,
  });
}

export function useRequestEmailChange() {
  return useMutation({
    mutationFn: (newEmail: string) =>
      api.account.accountRequestEmailChange({ new_email: newEmail }),
  });
}

export function useVerifyEmailChange() {
  const setMe = useSetMe();
  return useMutation({
    mutationFn: (v: { newEmail: string; code: string }) =>
      api.account.accountVerifyEmailChange({ new_email: v.newEmail, code: v.code }),
    onSuccess: setMe,
  });
}

function useAddressInvalidate() {
  const queryClient = useQueryClient();
  return () => queryClient.invalidateQueries({ queryKey: checkoutKeys.addresses() });
}

export function useUpdateAddress() {
  const invalidate = useAddressInvalidate();
  return useMutation({
    mutationFn: (v: { id: string; body: AddressIn }) =>
      api.addresses.addressesUpdate({ addressId: v.id }, v.body),
    onSuccess: invalidate,
  });
}

export function useDeleteAddress() {
  const invalidate = useAddressInvalidate();
  return useMutation({
    mutationFn: (id: string) => api.addresses.addressesDelete({ addressId: id }),
    onSuccess: invalidate,
  });
}
