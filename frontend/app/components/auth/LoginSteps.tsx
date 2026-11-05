import { useEffect, useId, useRef, useState, type FormEvent } from "react";

import { apiErrorCode, apiErrorDetails } from "~/api/client";
import { useRequestLoginCode, useVerifyLoginCode, type LoginScope } from "~/api/queries/auth";
import { RequiredMark } from "~/components/ui/RequiredMark";
import { t } from "~/i18n/id";
import { emailError } from "~/lib/validation";

/** The email → code steps, shared by /masuk (P17) and /admin/masuk (D25). */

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

/** The look differs per page: the shop follows the brand, the admin stays neutral (D31). */
export interface LoginUi {
  text: string;
  muted: string;
  title: string;
  input: string;
  button: string;
  link: string;
  linkQuiet: string;
}

export const shopLoginUi: LoginUi = {
  text: "text-navy-900",
  muted: "text-navy-700",
  title: "text-2xl text-navy-900",
  input:
    "mt-2 h-12 w-full rounded-xl border border-navy-700/40 bg-white px-4 text-base text-navy-900 outline-none focus-visible:border-navy-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-navy-900",
  button:
    "mt-5 inline-flex h-12 w-full items-center justify-center rounded-full bg-navy-900 font-semibold text-white hover:bg-navy-950 disabled:opacity-60",
  link: "min-h-11 font-semibold text-navy-900 underline disabled:text-muted disabled:no-underline",
  linkQuiet: "min-h-11 text-navy-700 underline",
};

export function EmailStep({
  ui,
  lead,
  scope = "shop",
  onSent,
}: {
  ui: LoginUi;
  lead: string;
  scope?: LoginScope;
  onSent: (email: string, resendAfter: number) => void;
}) {
  const id = useId();
  const [email, setEmail] = useState("");
  const [attempted, setAttempted] = useState(false);
  const send = useRequestLoginCode(scope);
  const value = email.trim();
  const invalid = emailError(value, t.auth.email, { required: true });
  const error = (attempted ? invalid : undefined) ?? (send.isError ? errorText(send.error) : null);

  function submit(e: FormEvent) {
    e.preventDefault();
    setAttempted(true);
    if (invalid) return;
    send.mutate(value, { onSuccess: (res) => onSent(value, res.resend_after) });
  }

  return (
    <form onSubmit={submit} noValidate>
      <p className={ui.muted}>{lead}</p>
      <label htmlFor={`${id}-email`} className={`mt-6 block font-semibold ${ui.text}`}>
        {t.auth.email}
        <RequiredMark />
      </label>
      <input
        id={`${id}-email`}
        type="email"
        inputMode="email"
        autoComplete="email"
        required
        autoFocus
        value={email}
        onChange={(e) => {
          setEmail(e.target.value);
          if (send.isError) send.reset();
        }}
        placeholder={t.auth.emailPlaceholder}
        aria-invalid={!!error}
        aria-describedby={error ? `${id}-error` : undefined}
        className={ui.input}
      />
      {error ? (
        <p id={`${id}-error`} role="alert" className="mt-2 text-sm text-red-700">
          {error}
        </p>
      ) : null}
      <button type="submit" disabled={send.isPending} className={ui.button}>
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

export function CodeStep({
  ui,
  scope = "shop",
  email,
  resendAt,
  onResent,
  onChangeEmail,
  onVerified,
}: {
  ui: LoginUi;
  scope?: LoginScope;
  email: string;
  resendAt: number;
  onResent: (resendAfter: number) => void;
  onChangeEmail: () => void;
  onVerified: () => void;
}) {
  const id = useId();
  const [code, setCode] = useState("");
  const [attempted, setAttempted] = useState(false);
  const verify = useVerifyLoginCode(scope);
  const resend = useRequestLoginCode(scope);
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

  const invalid = !code
    ? t.validation.required(t.auth.code)
    : code.length !== 6
      ? t.validation.codeDigits
      : null;
  const apiError = verify.isError ? verify.error : resend.isError ? resend.error : null;
  const error = (attempted ? invalid : null) ?? (apiError ? errorText(apiError) : null);

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        setAttempted(true);
        submit(code);
      }}
      noValidate
    >
      <h2 className={ui.title}>{t.auth.codeTitle}</h2>
      <p className={`mt-2 ${ui.muted}`}>{t.auth.codeLead(email)}</p>
      <label htmlFor={`${id}-code`} className={`mt-6 block font-semibold ${ui.text}`}>
        {t.auth.code}
        <RequiredMark />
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
        aria-invalid={!!error}
        aria-describedby={error ? `${id}-error` : undefined}
        className={`${ui.input} text-center font-mono text-2xl tracking-[0.5em]`}
      />
      {error ? (
        <p id={`${id}-error`} role="alert" className="mt-2 text-sm text-red-700">
          {error}
        </p>
      ) : null}
      <button type="submit" disabled={verify.isPending} className={ui.button}>
        {verify.isPending ? t.auth.verifying : t.auth.verify}
      </button>
      <div className="mt-5 flex flex-wrap items-center justify-between gap-3 text-sm">
        <button
          type="button"
          onClick={resendCode}
          disabled={wait > 0 || resend.isPending}
          className={ui.link}
        >
          {wait > 0 ? t.auth.resendIn(wait) : t.auth.resend}
        </button>
        <button type="button" onClick={onChangeEmail} className={ui.linkQuiet}>
          {t.auth.changeEmail}
        </button>
      </div>
    </form>
  );
}
