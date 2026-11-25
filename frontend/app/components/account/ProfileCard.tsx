import { useState } from "react";

import type { MeRead } from "~/api/generated/api";
import { useUpdateProfile } from "~/api/queries/account";
import { ShopField, fieldAria, inputCls } from "~/components/checkout/AddressFields";
import { t } from "~/i18n/id";
import { PHONE_PATTERN, normalizePhone } from "~/lib/checkoutRules";
import { textError, type FieldErrors } from "~/lib/validation";

const a = t.account;

export function profileErrors(name: string, phone: string): FieldErrors {
  const p = normalizePhone(phone);
  // Letters only normalise to "", which would quietly clear the phone: that's an error instead.
  const typedSomething = !["", "+", "+62"].includes(phone.trim());
  const blank = p === "" || p === "+62";
  return {
    name: textError(name, a.name, { max: 120 }),
    phone:
      (blank && !typedSomething) || (!blank && PHONE_PATTERN.test(p))
        ? undefined
        : t.address.phoneFormat,
  };
}

/** P9: name and phone. Both are optional; checkout asks for a recipient and phone anyway. */
export function ProfileCard({ me }: { me: MeRead }) {
  const [name, setName] = useState(me.name ?? "");
  const [phone, setPhone] = useState(me.phone ?? "");
  const [attempted, setAttempted] = useState(false);
  const save = useUpdateProfile();
  const errors = profileErrors(name, phone);
  const err = (k: string) => (attempted ? errors[k] : undefined);
  const dirty = name.trim() !== (me.name ?? "") || normalizePhone(phone) !== (me.phone ?? "");

  return (
    <form
      noValidate
      onSubmit={(e) => {
        e.preventDefault();
        if (errors.name || errors.phone) {
          setAttempted(true);
          return;
        }
        const p = normalizePhone(phone);
        save.mutate(
          { name: name.trim(), phone: p === "+62" ? "" : p },
          { onSuccess: (updated) => setPhone(updated.phone ?? "") },
        );
      }}
      className="rounded-card bg-card p-6"
    >
      <h2 className="text-xl text-navy-900">{a.profile}</h2>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        <ShopField id="profile-name" label={a.name} error={err("name")}>
          <input
            {...fieldAria("profile-name", err("name"))}
            autoComplete="name"
            maxLength={120}
            value={name}
            onChange={(e) => {
              save.reset();
              setName(e.target.value);
            }}
            className={inputCls}
          />
        </ShopField>
        <ShopField id="profile-phone" label={a.phone} error={err("phone")} hint={a.phoneHint}>
          <input
            {...fieldAria("profile-phone", err("phone"), a.phoneHint)}
            type="tel"
            inputMode="tel"
            autoComplete="tel"
            value={phone}
            onChange={(e) => {
              save.reset();
              setPhone(e.target.value);
            }}
            className={inputCls}
          />
        </ShopField>
      </div>
      <div className="mt-5 flex flex-wrap items-center gap-4">
        <button
          type="submit"
          disabled={save.isPending || !dirty}
          className="min-h-12 rounded-full bg-sun-400 px-7 font-semibold text-navy-900 hover:bg-sun-500 active:scale-[0.98] disabled:opacity-50"
        >
          {save.isPending ? a.saving : a.save}
        </button>
        <span role="status" className="text-sm">
          {save.isSuccess && !dirty ? (
            <span className="text-green-800">{a.saved}</span>
          ) : save.isError ? (
            <span className="text-red-700">{a.saveFailed}</span>
          ) : null}
        </span>
      </div>
    </form>
  );
}
