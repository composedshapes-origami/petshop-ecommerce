import * as Dialog from "@radix-ui/react-dialog";
import { useState } from "react";

import type { CustomerAddressRead } from "~/api/generated/api";
import { useDeleteAddress, useUpdateAddress } from "~/api/queries/account";
import { useAddresses, useCreateAddress } from "~/api/queries/checkout";
import { AddressFields } from "~/components/checkout/AddressFields";
import { t } from "~/i18n/id";
import {
  addressBody,
  addressErrors,
  emptyAddress,
  normalizePhone,
  type AddressForm,
} from "~/lib/checkoutRules";
import { useFormErrors } from "~/lib/useFormErrors";

const a = t.account;

function toForm(addr: CustomerAddressRead): AddressForm {
  return {
    label: addr.label,
    recipient: addr.recipient,
    phone: normalizePhone(addr.phone),
    province_id: addr.province_id ?? "",
    city_id: addr.city_id ?? "",
    district_id: addr.district_id ?? "",
    postal_code: addr.postal_code,
    street: addr.street,
    notes: addr.notes,
  };
}

type Editing = { id: string | null; form: AddressForm; isDefault: boolean };

/** P9: the customer's saved addresses (R13): add, change, choose the main one, delete. */
export function AddressBook() {
  const list = useAddresses();
  const [editing, setEditing] = useState<Editing | null>(null);
  const [removing, setRemoving] = useState<string | null>(null);
  const remove = useDeleteAddress();
  // The storefront has no toasts (they're admin-only), so results show right here.
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null);

  return (
    <section className="rounded-card bg-card p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl text-navy-900">{a.addresses}</h2>
          <p className="mt-1 text-sm text-muted">{a.addressesLead}</p>
        </div>
        <button
          type="button"
          onClick={() => setEditing({ id: null, form: emptyAddress, isDefault: false })}
          className="min-h-11 rounded-full border border-navy-900 px-5 font-semibold text-navy-900 hover:bg-white"
        >
          {a.addAddress}
        </button>
      </div>

      <p
        role="status"
        className={`mt-3 min-h-6 text-sm ${notice?.ok === false ? "text-red-700" : "text-green-800"}`}
      >
        {notice?.text ?? ""}
      </p>

      {list.isPending ? (
        <p className="mt-4 text-muted" role="status">
          {a.loading}
        </p>
      ) : (list.data ?? []).length === 0 ? (
        <p className="mt-4 text-muted">{a.addressEmpty}</p>
      ) : (
        <ul className="mt-4 grid gap-3 md:grid-cols-2">
          {(list.data ?? []).map((addr) => (
            <li key={addr.id} className="flex flex-col rounded-xl bg-white p-4">
              <p className="flex flex-wrap items-center gap-2 font-semibold text-navy-900">
                {addr.label || addr.recipient}
                {addr.is_default ? (
                  <span className="rounded-full bg-sun-400 px-2 py-0.5 text-xs">{a.isDefault}</span>
                ) : null}
              </p>
              <address className="mt-1 text-sm text-navy-700 not-italic">
                {addr.recipient} · {addr.phone}
                <br />
                {addr.street}
                <br />
                {addr.district}, {addr.city}, {addr.province} {addr.postal_code}
              </address>
              <div className="mt-3 flex flex-wrap gap-2 text-sm">
                <button
                  type="button"
                  onClick={() =>
                    setEditing({ id: addr.id, form: toForm(addr), isDefault: addr.is_default })
                  }
                  className="min-h-11 rounded-full px-3 font-medium underline"
                >
                  {a.edit}
                </button>
                {removing === addr.id ? (
                  <>
                    <button
                      type="button"
                      disabled={remove.isPending}
                      onClick={() =>
                        remove.mutate(addr.id, {
                          onSuccess: () => {
                            setRemoving(null);
                            setNotice({ ok: true, text: a.addressRemoved });
                          },
                          onError: () => setNotice({ ok: false, text: a.removeFailed }),
                        })
                      }
                      className="min-h-11 rounded-full bg-red-700 px-4 font-semibold text-white"
                    >
                      {a.yesRemove}
                    </button>
                    <button
                      type="button"
                      onClick={() => setRemoving(null)}
                      className="min-h-11 rounded-full px-3 underline"
                    >
                      {a.cancel}
                    </button>
                  </>
                ) : (
                  <button
                    type="button"
                    aria-label={`${a.remove} ${addr.label || addr.recipient}`}
                    onClick={() => setRemoving(addr.id)}
                    className="min-h-11 rounded-full px-3 text-red-700 underline"
                  >
                    {a.remove}
                  </button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}

      <AddressDialog
        editing={editing}
        onClose={() => setEditing(null)}
        onSaved={() => setNotice({ ok: true, text: a.addressSaved })}
      />
    </section>
  );
}

function AddressDialog({
  editing,
  onClose,
  onSaved,
}: {
  editing: Editing | null;
  onClose: () => void;
  onSaved: () => void;
}) {
  return (
    <Dialog.Root open={editing !== null} onOpenChange={(open) => !open && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-navy-950/60" />
        <Dialog.Content
          aria-describedby={undefined}
          className="fixed inset-x-0 bottom-0 z-50 max-h-[92dvh] overflow-y-auto rounded-t-card bg-white p-5 md:inset-auto md:top-1/2 md:left-1/2 md:w-full md:max-w-2xl md:-translate-x-1/2 md:-translate-y-1/2 md:rounded-card md:p-8"
        >
          {/* A fresh form each time it opens (key), so nothing carries over between addresses. */}
          {editing ? (
            <AddressForm
              key={editing.id ?? "new"}
              editing={editing}
              onClose={onClose}
              onSaved={onSaved}
            />
          ) : null}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

function AddressForm({
  editing,
  onClose,
  onSaved,
}: {
  editing: Editing;
  onClose: () => void;
  onSaved: () => void;
}) {
  const [form, setForm] = useState<AddressForm>(editing.form);
  const [isDefault, setIsDefault] = useState(editing.isDefault);
  const create = useCreateAddress();
  const update = useUpdateAddress();
  const pending = create.isPending || update.isPending;
  const [failure, setFailure] = useState<string | null>(null);
  const errors = useFormErrors(
    addressErrors(form),
    { form, isDefault },
    {
      labels: {
        recipient: t.address.recipient,
        phone: t.address.phone,
        province_id: t.address.province,
        city_id: t.address.city,
        district_id: t.address.district,
        postal_code: t.address.postalCode,
        street: t.address.street,
        label: t.address.label,
        notes: t.address.notes,
      },
    },
  );

  return (
    <form
      noValidate
      onSubmit={(e) => {
        e.preventDefault();
        setFailure(null);
        if (!errors.check()) return;
        void (async () => {
          const body = { ...addressBody(form), is_default: isDefault };
          try {
            if (editing.id) await update.mutateAsync({ id: editing.id, body });
            else await create.mutateAsync(body);
            onSaved();
            onClose();
          } catch (err) {
            // A rejected field shows under it; anything else shows here, inside the dialog.
            if (!errors.applyApi(err)) setFailure(a.addressFailed);
          }
        })();
      }}
    >
      <div className="mb-5 flex items-start justify-between gap-4">
        <Dialog.Title className="font-display text-2xl text-navy-900">
          {editing.id ? a.editTitle : a.newTitle}
        </Dialog.Title>
        <Dialog.Close
          aria-label={a.close}
          className="inline-flex size-11 items-center justify-center rounded-full hover:bg-card"
        >
          <span aria-hidden className="text-2xl">
            ×
          </span>
        </Dialog.Close>
      </div>
      <AddressFields value={form} onChange={setForm} errorOf={errors.of} idPrefix="acct-addr" />
      <label className="mt-4 flex min-h-11 items-center gap-3">
        <input
          type="checkbox"
          checked={isDefault}
          onChange={(e) => setIsDefault(e.target.checked)}
          className="size-5 accent-navy-900"
        />
        {a.makeDefault}
      </label>
      {failure ? (
        <p role="alert" className="mt-4 rounded-lg bg-card p-3 text-red-700">
          {failure}
        </p>
      ) : null}
      <div className="mt-5 flex flex-wrap gap-3">
        <button
          type="submit"
          disabled={pending}
          className="min-h-12 rounded-full bg-sun-400 px-7 font-semibold text-navy-900 hover:bg-sun-500 disabled:opacity-60"
        >
          {pending ? a.saving : a.save}
        </button>
        <button type="button" onClick={onClose} className="min-h-12 px-4 underline">
          {a.cancel}
        </button>
      </div>
    </form>
  );
}
