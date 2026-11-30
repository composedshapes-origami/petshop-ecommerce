import { useEffect, useId, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";

import type { Route } from "./+types/checkout";
import { apiErrorCode } from "~/api/client";
import type { CustomerAddressRead, ShippingChoice, ShippingTierOption } from "~/api/generated/api";
import { useCart } from "~/api/queries/cart";
import { useAddresses, usePlaceOrder, useQuote, useShippingOptions } from "~/api/queries/checkout";
import { CartNotice, useRetryMerge } from "~/components/cart/CartNotice";
import { AddressFields, ShopField, fieldAria, inputCls } from "~/components/checkout/AddressFields";
import { t } from "~/i18n/id";
import {
  addressBody,
  addressErrors,
  checkoutApiFields,
  emptyAddress,
  voucherMessage,
  type AddressForm,
} from "~/lib/checkoutRules";
import { track } from "~/lib/analytics";
import { clearAttribution, currentAttribution } from "~/lib/attribution";
import { formatRupiah } from "~/lib/formatRupiah";
import { storeNameFrom } from "~/lib/meta";
import { useFormErrors } from "~/lib/useFormErrors";
import type { FieldErrors } from "~/lib/validation";
import { useSession } from "~/stores/session";

export function meta({ matches }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  return [{ title: `${t.checkout.title} | ${store}` }, { name: "robots", content: "noindex" }];
}

const c = t.checkout;

function errorText(code: string | null): string {
  return code && code in c.errors ? c.errors[code as keyof typeof c.errors] : c.errors.generic;
}

/**
 * P7 (R13): address → shipping → voucher → summary → "Bayar Sekarang", on one page.
 * Login required (R12). The browser sends choices only; the server prices everything.
 */
export default function Checkout() {
  const navigate = useNavigate();
  const status = useSession((s) => s.status);
  const { query: cartQuery, empty } = useCart();
  useRetryMerge();

  useEffect(() => {
    if (status === "anonymous") void navigate("/masuk?next=/checkout", { replace: true });
  }, [status, navigate]);

  const cart = cartQuery.data;
  // GA4 begin_checkout, once per visit to this page (M2, R26); a no-op without consent.
  const began = useRef(false);
  useEffect(() => {
    if (began.current || status !== "authenticated" || !cart?.ready || !cart.lines.length) return;
    began.current = true;
    track("begin_checkout", {
      currency: "IDR",
      value: cart.subtotal,
      items: cart.lines.map((l) => ({
        item_id: l.sku,
        item_name: l.product_name,
        item_variant: l.variant_name,
        price: l.unit_price,
        quantity: l.quantity,
      })),
    });
  }, [cart, status]);

  return (
    <>
      <section className="hero-wave pb-20 text-center">
        <h1 className="pt-14 text-4xl text-navy-900 md:text-5xl">{c.title}</h1>
      </section>
      <section className="mx-auto max-w-5xl px-4 py-10">
        <CartNotice />
        {status !== "authenticated" || cartQuery.isPending ? (
          <p role="status" className="text-muted">
            {c.loading}
          </p>
        ) : empty || !cart ? (
          <div>
            <p className="text-muted">{c.emptyCart}</p>
            <Link to="/belanja" className="mt-3 inline-block font-semibold text-navy-900 underline">
              {t.cart.continue}
            </Link>
          </div>
        ) : !cart.ready ? (
          <div role="alert">
            <p className="text-red-700">{t.cart.notReady}</p>
            <Link
              to="/keranjang"
              className="mt-3 inline-block font-semibold text-navy-900 underline"
            >
              {c.backToCart}
            </Link>
          </div>
        ) : (
          <CheckoutForm
            subtotal={cart.subtotal}
            weight={cart.weight_grams}
            itemCount={cart.item_count}
          />
        )}
      </section>
    </>
  );
}

function CheckoutForm({
  subtotal,
  weight,
  itemCount,
}: {
  subtotal: number;
  weight: number;
  itemCount: number;
}) {
  const navigate = useNavigate();
  const uid = useId();
  const addresses = useAddresses();
  const saved = addresses.data ?? [];
  const [chosenId, setChosenId] = useState<string | "new" | null>(null);
  const [form, setForm] = useState<AddressForm>(emptyAddress);
  const [saveAddress, setSaveAddress] = useState(true);
  const [shipping, setShipping] = useState<ShippingChoice | null>(null);
  const [voucherInput, setVoucherInput] = useState("");
  const [voucher, setVoucher] = useState<string | null>(null);
  const [note, setNote] = useState("");
  const place = usePlaceOrder();
  const [failure, setFailure] = useState<string | null>(null);

  // Default: the saved default address, or a new one when there's none.
  const mode: string = chosenId ?? (addresses.isSuccess ? (saved[0]?.id ?? "new") : "loading");
  const savedPick: CustomerAddressRead | undefined = saved.find((a) => a.id === mode);
  const districtId = mode === "new" ? form.district_id : (savedPick?.district_id ?? "");

  const options = useShippingOptions(districtId, weight);
  const tiers = options.data?.tiers ?? [];
  const pickStillThere =
    shipping &&
    tiers.some(
      (tier) =>
        tier.tier === shipping.tier &&
        tier.services.some(
          (s) =>
            s.courier_code === shipping.courier_code && s.service_code === shipping.service_code,
        ),
    );
  const currentShipping = pickStillThere ? shipping : null;

  const quote = useQuote(
    {
      district_id: districtId || null,
      shipping: currentShipping,
      voucher_code: voucher,
    },
    true,
  );
  const voucherError =
    quote.data?.voucher_error ??
    (apiErrorCode(quote.error) === "RATE_LIMITED" ? "RATE_LIMITED" : null);

  const client: FieldErrors = {
    ...(mode === "new" ? addressErrors(form, "address.") : {}),
    shipping: currentShipping ? undefined : c.chooseShipping,
  };
  const errors = useFormErrors(
    client,
    { mode, form, currentShipping, voucher, note },
    checkoutApiFields,
  );

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setFailure(null);
    if (!errors.check() || !currentShipping) return;
    try {
      const res = await place.mutateAsync({
        ...(mode === "new"
          ? { address: addressBody(form), save_address: saveAddress }
          : { address_id: mode }),
        shipping: currentShipping,
        voucher_code: voucher && !voucherError ? voucher : null,
        note: note.trim(),
        attribution: currentAttribution(),
      });
      clearAttribution(); // stored on the order now (R26)
      void navigate(`/checkout/bayar/${res.order.id}`, { state: { openSnap: true } });
    } catch (err) {
      if (!errors.applyApi(err)) setFailure(errorText(apiErrorCode(err)));
    }
  }

  const q = quote.data;
  return (
    <form
      onSubmit={(e) => void submit(e)}
      noValidate
      className="grid gap-6 lg:grid-cols-[1fr_22rem]"
    >
      <div className="space-y-6">
        {/* 1. Address */}
        <fieldset aria-labelledby={`${uid}-stepAddress`} className="rounded-card bg-card p-5">
          <h2 id={`${uid}-stepAddress`} className="mb-4 text-xl text-navy-900">
            {c.stepAddress}
          </h2>
          {saved.length > 0 ? (
            <div role="radiogroup" aria-label={c.savedAddresses} className="mb-4 space-y-2">
              {saved.map((a) => (
                <label
                  key={a.id}
                  className="flex cursor-pointer gap-3 rounded-xl border border-navy-700/20 bg-white p-3 has-checked:border-navy-900"
                >
                  <input
                    type="radio"
                    name={`${uid}-address`}
                    checked={mode === a.id}
                    onChange={() => setChosenId(a.id)}
                    className="mt-1 size-5 accent-navy-900"
                  />
                  <span className="text-sm text-navy-700">
                    <span className="font-semibold text-navy-900">
                      {a.recipient} · {a.phone}
                    </span>
                    {a.label ? <span className="ml-2 text-muted">({a.label})</span> : null}
                    {a.is_default ? (
                      <span className="ml-2 rounded-full bg-sun-400 px-2 py-0.5 text-xs font-semibold text-navy-950">
                        {c.defaultBadge}
                      </span>
                    ) : null}
                    <br />
                    {a.street}, {a.district}, {a.city}, {a.province} {a.postal_code}
                    {!a.district_id ? (
                      <span className="block text-red-700">{c.errors.ADDRESS_INCOMPLETE}</span>
                    ) : null}
                  </span>
                </label>
              ))}
              <label className="flex cursor-pointer items-center gap-3 rounded-xl border border-navy-700/20 bg-white p-3 has-checked:border-navy-900">
                <input
                  type="radio"
                  name={`${uid}-address`}
                  checked={mode === "new"}
                  onChange={() => setChosenId("new")}
                  className="size-5 accent-navy-900"
                />
                <span className="font-semibold text-navy-900">{c.useNewAddress}</span>
              </label>
            </div>
          ) : null}
          {mode === "new" ? (
            <>
              <AddressFields
                value={form}
                onChange={setForm}
                errorOf={errors.of}
                idPrefix={`${uid}-addr`}
                errorPrefix="address."
              />
              <label className="mt-4 flex min-h-11 items-center gap-3 text-navy-900">
                <input
                  type="checkbox"
                  checked={saveAddress}
                  onChange={(e) => setSaveAddress(e.target.checked)}
                  className="size-5 accent-navy-900"
                />
                {c.saveAddress}
              </label>
            </>
          ) : null}
        </fieldset>

        {/* 2. Shipping */}
        <fieldset aria-labelledby={`${uid}-stepShipping`} className="rounded-card bg-card p-5">
          <h2 id={`${uid}-stepShipping`} className="mb-1 text-xl text-navy-900">
            {c.stepShipping}
          </h2>
          <p className="mb-4 text-sm text-muted">{c.weight(weight)}</p>
          <ShippingPicker
            districtId={districtId}
            loading={options.isFetching && !options.data}
            failed={options.isError ? errorText(apiErrorCode(options.error)) : null}
            tiers={tiers}
            value={currentShipping}
            onChange={setShipping}
            name={`${uid}-ship`}
          />
          {errors.of("shipping") ? (
            <p data-field-error className="mt-2 text-sm text-red-700">
              {errors.of("shipping")}
            </p>
          ) : null}
        </fieldset>

        {/* 3. Voucher */}
        <fieldset aria-labelledby={`${uid}-stepVoucher`} className="rounded-card bg-card p-5">
          <h2 id={`${uid}-stepVoucher`} className="mb-4 text-xl text-navy-900">
            {c.stepVoucher}
          </h2>
          {voucher && !voucherError ? (
            <div className="flex flex-wrap items-center gap-3">
              <p role="status" className="text-green-800">
                {c.voucherApplied(voucher)}
              </p>
              <button
                type="button"
                onClick={() => {
                  setVoucher(null);
                  setVoucherInput("");
                }}
                className="min-h-11 text-sm font-semibold text-navy-900 underline"
              >
                {c.removeVoucher}
              </button>
            </div>
          ) : (
            <ShopField
              id={`${uid}-voucher`}
              label={c.voucher}
              error={voucher ? voucherMessage(voucherError) : errors.of("voucher_code")}
            >
              <div className="flex gap-2">
                <input
                  {...fieldAria(
                    `${uid}-voucher`,
                    voucher ? voucherMessage(voucherError) : undefined,
                  )}
                  value={voucherInput}
                  placeholder={c.voucherPlaceholder}
                  autoCapitalize="characters"
                  maxLength={40}
                  onChange={(e) => {
                    setVoucherInput(e.target.value);
                    if (!e.target.value.trim()) setVoucher(null);
                  }}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      setVoucher(voucherInput.trim().toUpperCase() || null);
                    }
                  }}
                  className={`${inputCls} uppercase`}
                />
                <button
                  type="button"
                  disabled={!voucherInput.trim() || quote.isFetching}
                  onClick={() => setVoucher(voucherInput.trim().toUpperCase() || null)}
                  className="mt-1 h-12 shrink-0 rounded-full border border-navy-900 px-5 font-semibold text-navy-900 disabled:opacity-50"
                >
                  {c.applyVoucher}
                </button>
              </div>
            </ShopField>
          )}
        </fieldset>

        <div className="rounded-card bg-card p-5">
          <ShopField id={`${uid}-note`} label={c.note} error={errors.of("note")}>
            <textarea
              {...fieldAria(`${uid}-note`, errors.of("note"))}
              rows={2}
              maxLength={500}
              placeholder={c.notePlaceholder}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              className={`${inputCls} h-auto py-3`}
            />
          </ShopField>
        </div>
      </div>

      {/* 4. Summary */}
      <aside
        className="h-fit rounded-card bg-card p-5 lg:sticky lg:top-20"
        aria-label={c.stepSummary}
      >
        <h2 className="mb-4 text-xl text-navy-900">{c.stepSummary}</h2>
        <p className="mb-3 text-sm text-muted">{t.cart.items(itemCount)}</p>
        <dl className="space-y-2 text-navy-700">
          <Row label={c.subtotal} value={formatRupiah(q?.subtotal ?? subtotal)} />
          {q && q.discount > 0 ? (
            <Row label={c.discount} value={formatRupiah(-q.discount)} />
          ) : null}
          <Row
            label={c.shipping}
            value={currentShipping && q ? formatRupiah(q.shipping_cost) : c.shippingTbd}
          />
          {q && q.shipping_discount > 0 ? (
            <Row label={c.shippingDiscount} value={formatRupiah(-q.shipping_discount)} />
          ) : null}
        </dl>
        <div className="mt-4 flex items-baseline justify-between border-t border-navy-900/10 pt-4">
          <span className="font-semibold text-navy-900">{c.total}</span>
          <span className="text-2xl font-bold text-navy-900" aria-live="polite">
            {formatRupiah(q?.total ?? subtotal)}
          </span>
        </div>
        {failure ? (
          <p role="alert" className="mt-3 text-sm text-red-700">
            {failure}{" "}
            {apiErrorCode(place.error) === "CART_CHANGED" ||
            apiErrorCode(place.error) === "OUT_OF_STOCK" ? (
              <Link to="/keranjang" className="font-semibold underline">
                {c.backToCart}
              </Link>
            ) : null}
          </p>
        ) : null}
        <button
          type="submit"
          disabled={place.isPending}
          className="mt-5 inline-flex h-12 w-full items-center justify-center rounded-full bg-navy-900 font-semibold text-white hover:bg-navy-950 disabled:opacity-60"
        >
          {place.isPending ? c.placing : c.payNow}
        </button>
        <p className="mt-3 text-xs text-muted">{t.payment.methods}</p>
      </aside>
    </form>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-3">
      <dt>{label}</dt>
      <dd className="font-semibold text-navy-900">{value}</dd>
    </div>
  );
}

/** R16: tiers in order, each with its courier services (price and ETA). */
function ShippingPicker({
  districtId,
  loading,
  failed,
  tiers,
  value,
  onChange,
  name,
}: {
  districtId: string;
  loading: boolean;
  failed: string | null;
  tiers: ShippingTierOption[];
  value: ShippingChoice | null;
  onChange: (v: ShippingChoice) => void;
  name: string;
}) {
  if (!districtId) return <p className="text-muted">{c.chooseAddressFirst}</p>;
  if (loading)
    return (
      <p role="status" className="text-muted">
        {c.loadingRates}
      </p>
    );
  if (failed)
    return (
      <p role="alert" className="text-red-700">
        {failed}
      </p>
    );
  if (tiers.length === 0) return <p className="text-navy-700">{c.noRates}</p>;
  return (
    <div className="space-y-4" role="radiogroup" aria-label={c.stepShipping}>
      {tiers.map((tier) => (
        <div key={tier.tier}>
          <h3 className="mb-2 font-semibold text-navy-900">{c.tiers[tier.tier]}</h3>
          <div className="space-y-2">
            {tier.services.map((s) => {
              const checked =
                value?.tier === tier.tier &&
                value.courier_code === s.courier_code &&
                value.service_code === s.service_code;
              return (
                <label
                  key={`${s.courier_code}-${s.service_code}`}
                  className="flex min-h-11 cursor-pointer items-center gap-3 rounded-xl border border-navy-700/20 bg-white p-3 has-checked:border-navy-900"
                >
                  <input
                    type="radio"
                    name={name}
                    checked={checked}
                    onChange={() =>
                      onChange({
                        tier: tier.tier,
                        courier_code: s.courier_code,
                        service_code: s.service_code,
                      })
                    }
                    className="size-5 accent-navy-900"
                  />
                  <span className="flex-1 text-sm">
                    <span className="font-semibold text-navy-900">{s.service_name}</span>
                    {c.etd(s.etd) ? <span className="block text-muted">{c.etd(s.etd)}</span> : null}
                  </span>
                  <span className="font-semibold text-navy-900">{formatRupiah(s.cost)}</span>
                </label>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
}
