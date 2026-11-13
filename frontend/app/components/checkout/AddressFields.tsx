import type { Dispatch, ReactNode, SetStateAction } from "react";

import { useCities, useDistricts, useProvinces } from "~/api/queries/checkout";
import { RequiredMark } from "~/components/ui/RequiredMark";
import { t } from "~/i18n/id";
import type { AddressForm } from "~/lib/checkoutRules";

const a = t.address;

export const inputCls =
  "mt-1 h-12 w-full rounded-xl border border-navy-700/40 bg-white px-4 text-base text-navy-900 outline-none focus-visible:border-navy-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-900 aria-invalid:border-red-700 disabled:bg-card disabled:text-muted";

/** A storefront field: label (with N9's `*`), the control, a hint, and the error under it. */
export function ShopField({
  id,
  label,
  required = false,
  error,
  hint,
  children,
}: {
  id: string;
  label: string;
  required?: boolean;
  error?: string;
  hint?: string;
  children: ReactNode;
}) {
  return (
    <div>
      <label htmlFor={id} className="block text-sm font-semibold text-navy-900">
        {label}
        {required ? <RequiredMark /> : null}
      </label>
      {children}
      {hint && !error ? (
        <p id={`${id}-hint`} className="mt-1 text-xs text-muted">
          {hint}
        </p>
      ) : null}
      {error ? (
        <p
          id={`${id}-error`}
          data-field-error
          data-control={id}
          className="mt-1 text-sm text-red-700"
        >
          {error}
        </p>
      ) : null}
    </div>
  );
}

/** aria wiring for a control inside ShopField. */
export function fieldAria(id: string, error?: string, hint?: string) {
  return {
    id,
    "aria-invalid": error ? true : undefined,
    "aria-describedby": error ? `${id}-error` : hint ? `${id}-hint` : undefined,
  } as const;
}

/**
 * R13's Indonesian address: recipient, +62 phone, province → city → district from
 * KiriminAja's coverage (D10), postal code, street, notes. Picking a province clears
 * the city and district below it.
 */
export function AddressFields({
  value,
  onChange,
  errorOf,
  idPrefix,
  errorPrefix = "",
}: {
  value: AddressForm;
  onChange: Dispatch<SetStateAction<AddressForm>>;
  errorOf: (key: string) => string | undefined;
  idPrefix: string;
  /** API field path prefix, e.g. `address.` in the checkout body. */
  errorPrefix?: string;
}) {
  const provinces = useProvinces();
  const cities = useCities(value.province_id);
  const districts = useDistricts(value.city_id);
  // Functional updates: two quick changes (autofill) must not overwrite each other.
  const set = (patch: Partial<AddressForm> | ((prev: AddressForm) => Partial<AddressForm>)) =>
    onChange((prev) => ({ ...prev, ...(typeof patch === "function" ? patch(prev) : patch) }));
  const id = (k: string) => `${idPrefix}-${k}`;
  const err = (k: string) => errorOf(`${errorPrefix}${k}`);
  const areasFailed = provinces.isError || cities.isError || districts.isError;

  function areaSelect(
    key: "province_id" | "city_id" | "district_id",
    label: string,
    list: { id: string; name: string; postal_code?: string | null }[] | undefined,
    loading: boolean,
    parentMissing: string | null,
    pick: (areaId: string) => void,
  ) {
    const e = err(key);
    return (
      <ShopField id={id(key)} label={label} required error={e}>
        <select
          {...fieldAria(id(key), e)}
          required
          value={value[key]}
          disabled={parentMissing !== null || loading}
          onChange={(ev) => pick(ev.target.value)}
          className={inputCls}
        >
          <option value="">
            {parentMissing
              ? a.chooseFirst(parentMissing)
              : loading
                ? a.loadingAreas
                : a.choose(label)}
          </option>
          {(list ?? []).map((area) => (
            <option key={area.id} value={area.id}>
              {area.name}
            </option>
          ))}
        </select>
      </ShopField>
    );
  }

  return (
    <div className="grid gap-4 md:grid-cols-2">
      <ShopField id={id("recipient")} label={a.recipient} required error={err("recipient")}>
        <input
          {...fieldAria(id("recipient"), err("recipient"))}
          required
          autoComplete="name"
          value={value.recipient}
          onChange={(e) => set({ recipient: e.target.value })}
          className={inputCls}
        />
      </ShopField>
      <ShopField id={id("phone")} label={a.phone} required error={err("phone")} hint={a.phoneHint}>
        <input
          {...fieldAria(id("phone"), err("phone"), a.phoneHint)}
          required
          type="tel"
          inputMode="tel"
          autoComplete="tel"
          value={value.phone}
          onChange={(e) => set({ phone: e.target.value })}
          className={inputCls}
        />
      </ShopField>
      {areaSelect("province_id", a.province, provinces.data, provinces.isPending, null, (v) =>
        set({ province_id: v, city_id: "", district_id: "" }),
      )}
      {areaSelect(
        "city_id",
        a.city,
        cities.data,
        cities.isFetching,
        value.province_id ? null : a.province,
        (v) => {
          const city = cities.data?.find((c) => c.id === v);
          set((prev) => ({
            city_id: v,
            district_id: "",
            // KiriminAja gives a city-level postal code; a good default the customer can change.
            postal_code: prev.postal_code || city?.postal_code || "",
          }));
        },
      )}
      {areaSelect(
        "district_id",
        a.district,
        districts.data,
        districts.isFetching,
        value.city_id ? null : a.city,
        (v) => set({ district_id: v }),
      )}
      <ShopField id={id("postal_code")} label={a.postalCode} required error={err("postal_code")}>
        <input
          {...fieldAria(id("postal_code"), err("postal_code"))}
          required
          inputMode="numeric"
          autoComplete="postal-code"
          maxLength={5}
          value={value.postal_code}
          onChange={(e) => set({ postal_code: e.target.value.replace(/\D/g, "") })}
          className={inputCls}
        />
      </ShopField>
      {areasFailed ? (
        <p role="alert" className="text-sm text-red-700 md:col-span-2">
          {a.areasError}
        </p>
      ) : null}
      <div className="md:col-span-2">
        <ShopField id={id("street")} label={a.street} required error={err("street")}>
          <textarea
            {...fieldAria(id("street"), err("street"))}
            required
            autoComplete="street-address"
            rows={3}
            placeholder={a.streetPlaceholder}
            value={value.street}
            onChange={(e) => set({ street: e.target.value })}
            className={`${inputCls} h-auto min-h-24 py-3`}
          />
        </ShopField>
      </div>
      <ShopField id={id("notes")} label={a.notes} error={err("notes")}>
        <input
          {...fieldAria(id("notes"), err("notes"))}
          value={value.notes}
          onChange={(e) => set({ notes: e.target.value })}
          className={inputCls}
        />
      </ShopField>
      <ShopField id={id("label")} label={a.label} error={err("label")}>
        <input
          {...fieldAria(id("label"), err("label"))}
          placeholder={a.labelPlaceholder}
          value={value.label}
          onChange={(e) => set({ label: e.target.value })}
          className={inputCls}
        />
      </ShopField>
    </div>
  );
}
