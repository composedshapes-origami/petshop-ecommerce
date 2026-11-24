import {
  dehydrate,
  HydrationBoundary,
  QueryClient,
  useMutation,
  useQuery,
} from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import type { Route } from "./+types/contact";
import { api, apiErrorCode } from "~/api/client";
import { storeSettingsQuery } from "~/api/queries/content";
import { PageHero } from "~/components/layout/PageHero";
import { t } from "~/i18n/id";
import { storeNameFrom } from "~/lib/meta";
import { emailError, hasErrors, textError, type FieldErrors } from "~/lib/validation";

export async function loader() {
  const queryClient = new QueryClient();
  await queryClient.prefetchQuery(storeSettingsQuery());
  return { dehydratedState: dehydrate(queryClient) };
}

export function meta({ matches }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  return [
    { title: `${t.contact.title} | ${store}` },
    { name: "description", content: t.contact.lead },
    { tagName: "link", rel: "canonical", href: "/kontak" },
  ];
}

const PHONE = /^\+?\d[\d ]{7,17}$/;

interface Form {
  name: string;
  email: string;
  phone: string;
  message: string;
  website: string;
}
const EMPTY: Form = { name: "", email: "", phone: "", message: "", website: "" };

function validate(f: Form): FieldErrors {
  return {
    name: textError(f.name, t.contact.name, { required: true, min: 2, max: 100 }),
    email: emailError(f.email, t.contact.email, { required: true }),
    phone: textError(f.phone, t.contact.phone, {
      pattern: PHONE,
      patternMessage: t.contact.phoneFormat,
    }),
    message: textError(f.message, t.contact.message, { required: true, min: 10, max: 2000 }),
  };
}

function sendError(err: unknown): string {
  const code = apiErrorCode(err);
  const errors = t.contact.errors;
  return code && code in errors && code !== "generic"
    ? errors[code as keyof typeof errors]
    : errors.generic;
}

// The hooks live below the boundary: a useQuery beside it runs before it hydrates the
// prefetched data, so on the server it would render the page empty.
export default function Contact({ loaderData }: Route.ComponentProps) {
  return (
    <HydrationBoundary state={loaderData.dehydratedState}>
      <ContactForm />
    </HydrationBoundary>
  );
}

function ContactForm() {
  const { data: s } = useQuery(storeSettingsQuery());
  const [form, setForm] = useState<Form>(EMPTY);
  const [attempted, setAttempted] = useState(false);
  const errors = validate(form);
  const send = useMutation({
    mutationFn: () =>
      api.content.contentSendContact({
        name: form.name.trim(),
        email: form.email.trim(),
        phone: form.phone.trim(),
        message: form.message.trim(),
        website: form.website,
      }),
    onSuccess: () => {
      setForm(EMPTY);
      setAttempted(false);
    },
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (send.isPending) return;
    if (hasErrors(errors)) {
      setAttempted(true);
      const first = (["name", "email", "phone", "message"] as const).find((k) => errors[k]);
      if (first) document.getElementById(`contact-${first}`)?.focus();
      return;
    }
    send.mutate();
  };
  const set = (key: keyof Form) => (e: { target: { value: string } }) => {
    send.reset();
    setForm((f) => ({ ...f, [key]: e.target.value }));
  };

  const wa = s?.whatsapp
    ? `https://wa.me/${s.whatsapp}?text=${encodeURIComponent(s.whatsapp_message)}`
    : null;
  const field = "mt-1 h-12 w-full rounded-lg border border-navy-700/40 bg-white px-4";

  const input = (
    key: "name" | "email" | "phone",
    label: string,
    extra: object = {},
    hint?: string,
  ) => (
    <div>
      <label htmlFor={`contact-${key}`} className="font-semibold text-navy-900">
        {label}
        {hint ? <span className="ml-2 text-sm font-normal text-muted">{hint}</span> : null}
      </label>
      <input
        id={`contact-${key}`}
        value={form[key]}
        onChange={set(key)}
        aria-invalid={attempted && !!errors[key]}
        aria-describedby={attempted && errors[key] ? `contact-${key}-error` : undefined}
        className={field}
        {...extra}
      />
      {attempted && errors[key] ? (
        <p id={`contact-${key}-error`} role="alert" className="mt-1 text-sm text-red-700">
          {errors[key]}
        </p>
      ) : null}
    </div>
  );

  return (
    <>
      <PageHero title={t.contact.title} crumbs={[{ label: t.contact.title }]} />
      <div className="mx-auto grid max-w-6xl gap-10 px-4 py-10 md:py-16 lg:grid-cols-[1fr_22rem]">
        <section>
          <p className="mb-6 text-lg text-navy-700">{t.contact.lead}</p>
          {send.isSuccess ? (
            <div role="status" className="rounded-card bg-sage p-6">
              <p className="font-semibold text-navy-900">{t.contact.sent}</p>
              <button
                type="button"
                onClick={() => send.reset()}
                className="mt-3 min-h-11 font-medium underline"
              >
                {t.contact.sendAnother}
              </button>
            </div>
          ) : (
            <form onSubmit={submit} noValidate className="flex flex-col gap-5">
              {input("name", t.contact.name, { autoComplete: "name", maxLength: 100 })}
              {input("email", t.contact.email, {
                type: "email",
                inputMode: "email",
                autoComplete: "email",
                maxLength: 200,
              })}
              {input(
                "phone",
                t.contact.phone,
                { type: "tel", inputMode: "tel", autoComplete: "tel", maxLength: 18 },
                t.contact.phoneHint,
              )}
              <div>
                <label htmlFor="contact-message" className="font-semibold text-navy-900">
                  {t.contact.message}
                </label>
                <textarea
                  id="contact-message"
                  rows={6}
                  value={form.message}
                  onChange={set("message")}
                  maxLength={2000}
                  aria-invalid={attempted && !!errors.message}
                  aria-describedby={
                    attempted && errors.message ? "contact-message-error" : undefined
                  }
                  className="mt-1 w-full rounded-lg border border-navy-700/40 bg-white px-4 py-3"
                />
                {attempted && errors.message ? (
                  <p id="contact-message-error" role="alert" className="mt-1 text-sm text-red-700">
                    {errors.message}
                  </p>
                ) : null}
              </div>
              {/* Honeypot: people never see or reach it; a bot that fills it is dropped. */}
              <div aria-hidden className="absolute -left-[9999px] h-0 w-0 overflow-hidden">
                <label>
                  Website
                  <input
                    tabIndex={-1}
                    autoComplete="off"
                    value={form.website}
                    onChange={set("website")}
                  />
                </label>
              </div>
              {send.isError ? (
                <p role="alert" className="rounded-lg bg-card p-4 text-red-700">
                  {sendError(send.error)}
                </p>
              ) : null}
              <div>
                <button
                  type="submit"
                  disabled={send.isPending}
                  className="min-h-12 rounded-full bg-sun-400 px-8 font-semibold text-navy-900 hover:bg-sun-500 active:scale-[0.98] disabled:opacity-60"
                >
                  {send.isPending ? t.contact.sending : t.contact.send}
                </button>
              </div>
            </form>
          )}
        </section>

        <aside className="flex flex-col gap-6">
          {wa ? (
            <a
              href={wa}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-12 items-center justify-center rounded-full bg-navy-900 px-6 font-semibold text-white hover:bg-navy-700"
            >
              {t.contact.whatsapp}
            </a>
          ) : null}
          {s && (s.contact_email || s.phone || s.business_hours || s.address) ? (
            <div className="rounded-card bg-card p-6">
              <h2 className="mb-3 text-xl text-navy-900">{t.contact.details}</h2>
              <dl className="flex flex-col gap-3 text-navy-700">
                {s.contact_email ? (
                  <div>
                    <dt className="text-sm text-muted">{t.contact.email}</dt>
                    <dd>
                      <a href={`mailto:${s.contact_email}`} className="underline">
                        {s.contact_email}
                      </a>
                    </dd>
                  </div>
                ) : null}
                {s.phone ? (
                  <div>
                    <dt className="text-sm text-muted">{t.contact.phone}</dt>
                    <dd>
                      <a href={`tel:${s.phone}`} className="underline">
                        {s.phone}
                      </a>
                    </dd>
                  </div>
                ) : null}
                {s.business_hours ? (
                  <div>
                    <dt className="text-sm text-muted">{t.contact.hours}</dt>
                    <dd>{s.business_hours}</dd>
                  </div>
                ) : null}
                {s.address ? (
                  <div>
                    <dt className="text-sm text-muted">{t.contact.address}</dt>
                    <dd>{s.address}</dd>
                  </div>
                ) : null}
              </dl>
            </div>
          ) : null}
        </aside>
      </div>
      {s?.address ? (
        <section className="mx-auto max-w-6xl px-4 pb-16">
          <iframe
            title={t.contact.mapTitle}
            src={`https://www.google.com/maps?q=${encodeURIComponent(s.address)}&output=embed`}
            loading="lazy"
            referrerPolicy="no-referrer-when-downgrade"
            className="h-80 w-full rounded-card border-0"
          />
        </section>
      ) : null}
    </>
  );
}
