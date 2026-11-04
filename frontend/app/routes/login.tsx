import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router";

import type { Route } from "./+types/login";
import { apiErrorCode, apiErrorDetails } from "~/api/client";
import { useRequestLoginCode, useVerifyLoginCode } from "~/api/queries/auth";
import { t } from "~/i18n/id";
import { storeNameFrom } from "~/lib/meta";
import { safeNext } from "~/lib/safeNext";
import { useSession } from "~/stores/session";

export function meta({ matches }: Route.MetaArgs) {
  const store = storeNameFrom(matches);
  return [{ title: `${t.auth.title} | ${store}` }, { name: "robots", content: "noindex" }];
}

type Step = { kind: "email" } | { kind: "code"; email: string };

/** P17: email → 6-digit code (R20, D21). The same page serves customers, staff and superadmin. */
export default function Login() {
  const [params] = useSearchParams();
  const next = safeNext(params.get("next"));
  const navigate = useNavigate();
  const status = useSession((s) => s.status);
  const [step, setStep] = useState<Step>({ kind: "email" });
  const [resendAt, setResendAt] = useState(0);

  // Already logged in (e.g. back button after login): go on.
  useEffect(() => {
    if (status === "authenticated") void navigate(next, { replace: true });
  }, [status, next, navigate]);

  return (
    <>
      <section className="hero-wave pb-20 text-center">
        <h1 className="pt-14 text-4xl text-navy-900 md:text-5xl">{t.auth.title}</h1>
      </section>
      <section className="mx-auto max-w-md px-4 py-10">
        <div className="rounded-card bg-card p-6 md:p-8">
          {step.kind === "email" ? (
            <EmailStep
              onSent={(email, wait) => {
                setResendAt(Date.now() + wait * 1000);
                setStep({ kind: "code", email });
              }}
            />
          ) : (
            <CodeStep
              email={step.email}
              resendAt={resendAt}
              onResent={(wait) => setResendAt(Date.now() + wait * 1000)}
              onChangeEmail={() => setStep({ kind: "email" })}
              // TODO(M4, R12): POST /cart/merge with the guest cart before navigating.
              onVerified={() => void navigate(next, { replace: true })}
            />
          )}
        </div>
      </section>
    </>
  );
}

function errorText(err: unknown): string {
  const code = apiErrorCode(err);
  const errors = t.auth.errors;
  if (code === "INVALID_CODE") {
    const left = apiErrorDetails(err).attempts_left;
    return typeof left === "number" ? errors.INVALID_CODE_LEFT(left) : errors.INVALID_CODE;
  }
  if (code && code in errors && code !== "INVALID_CODE_LEFT") {
    return errors[code as keyof Omit<typeof errors, "INVALID_CODE_LEFT">];
  }
  return errors.generic;
}

function retryAfter(err: unknown): number | null {
  const value = apiErrorDetails(err).retry_after;
  return typeof value === "number" ? value : null;
}

const inputClass =
  "mt-2 h-12 w-full rounded-xl border border-navy-700/40 bg-white px-4 text-base text-navy-900 outline-none focus-visible:border-navy-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-900";
const primaryButton =
  "mt-5 inline-flex h-12 w-full items-center justify-center rounded-full bg-navy-900 font-semibold text-white hover:bg-navy-950 disabled:opacity-60";

function EmailStep({ onSent }: { onSent: (email: string, resendAfter: number) => void }) {
  const id = useId();
  const [email, setEmail] = useState("");
  const send = useRequestLoginCode();

  function submit(e: FormEvent) {
    e.preventDefault();
    const value = email.trim();
    send.mutate(value, { onSuccess: (res) => onSent(value, res.resend_after) });
  }

  return (
    <form onSubmit={submit} noValidate>
      <p className="text-navy-700">{t.auth.lead}</p>
      <label htmlFor={`${id}-email`} className="mt-6 block font-semibold text-navy-900">
        {t.auth.email}
      </label>
      <input
        id={`${id}-email`}
        type="email"
        inputMode="email"
        autoComplete="email"
        required
        autoFocus
        value={email}
        onChange={(e) => setEmail(e.target.value)}
        placeholder={t.auth.emailPlaceholder}
        aria-invalid={send.isError}
        aria-describedby={send.isError ? `${id}-error` : undefined}
        className={inputClass}
      />
      {send.isError ? (
        <p id={`${id}-error`} role="alert" className="mt-3 text-sm text-red-700">
          {errorText(send.error)}
        </p>
      ) : null}
      <button type="submit" disabled={send.isPending || !email.trim()} className={primaryButton}>
        {send.isPending ? t.auth.sending : t.auth.sendCode}
      </button>
    </form>
  );
}

function useSecondsUntil(at: number): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (at <= now) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [at, now]);
  return Math.max(0, Math.ceil((at - now) / 1000));
}

function CodeStep({
  email,
  resendAt,
  onResent,
  onChangeEmail,
  onVerified,
}: {
  email: string;
  resendAt: number;
  onResent: (resendAfter: number) => void;
  onChangeEmail: () => void;
  onVerified: () => void;
}) {
  const id = useId();
  const [code, setCode] = useState("");
  const verify = useVerifyLoginCode();
  const resend = useRequestLoginCode();
  const wait = useSecondsUntil(resendAt);
  const lastSubmitted = useRef("");

  function submit(value: string) {
    if (!/^\d{6}$/.test(value) || verify.isPending) return;
    lastSubmitted.current = value;
    verify.mutate({ email, code: value }, { onSuccess: onVerified });
  }

  function onInput(raw: string) {
    const digits = raw.replace(/\D/g, "").slice(0, 6);
    setCode(digits);
    // Auto-submit once 6 digits are in (typed, pasted, or filled from the SMS/email suggestion).
    if (digits.length === 6 && digits !== lastSubmitted.current) submit(digits);
  }

  function resendCode() {
    resend.mutate(email, {
      onSuccess: (res) => {
        setCode("");
        lastSubmitted.current = "";
        verify.reset();
        onResent(res.resend_after);
      },
      onError: (err) => {
        const after = retryAfter(err);
        if (after) onResent(after);
      },
    });
  }

  const error = verify.isError ? verify.error : resend.isError ? resend.error : null;

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        submit(code);
      }}
      noValidate
    >
      <h2 className="text-2xl text-navy-900">{t.auth.codeTitle}</h2>
      <p className="mt-2 text-navy-700">{t.auth.codeLead(email)}</p>
      <label htmlFor={`${id}-code`} className="mt-6 block font-semibold text-navy-900">
        {t.auth.code}
      </label>
      <input
        id={`${id}-code`}
        type="text"
        inputMode="numeric"
        autoComplete="one-time-code"
        pattern="\d{6}"
        maxLength={6}
        required
        autoFocus
        value={code}
        onChange={(e) => onInput(e.target.value)}
        aria-invalid={verify.isError}
        aria-describedby={error ? `${id}-error` : undefined}
        className={`${inputClass} text-center font-mono text-2xl tracking-[0.5em]`}
      />
      {error ? (
        <p id={`${id}-error`} role="alert" className="mt-3 text-sm text-red-700">
          {errorText(error)}
        </p>
      ) : null}
      <button
        type="submit"
        disabled={verify.isPending || code.length !== 6}
        className={primaryButton}
      >
        {verify.isPending ? t.auth.verifying : t.auth.verify}
      </button>
      <div className="mt-5 flex flex-wrap items-center justify-between gap-3 text-sm">
        <button
          type="button"
          onClick={resendCode}
          disabled={wait > 0 || resend.isPending}
          className="min-h-11 font-semibold text-navy-900 underline disabled:text-muted disabled:no-underline"
        >
          {wait > 0 ? t.auth.resendIn(wait) : t.auth.resend}
        </button>
        <button type="button" onClick={onChangeEmail} className="min-h-11 text-navy-700 underline">
          {t.auth.changeEmail}
        </button>
      </div>
    </form>
  );
}
