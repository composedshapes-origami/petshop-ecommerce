import { useState } from "react";

import { apiErrorCode, apiErrorDetails } from "~/api/client";
import type { MeRead } from "~/api/generated/api";
import { useRequestEmailChange, useVerifyEmailChange } from "~/api/queries/account";
import { ShopField, fieldAria, inputCls } from "~/components/checkout/AddressFields";
import { t } from "~/i18n/id";
import { emailError } from "~/lib/validation";

const a = t.account;

function message(err: unknown): string {
  const code = apiErrorCode(err);
  const e = a.emailErrors;
  if (code === "INVALID_CODE") {
    const left = apiErrorDetails(err).attempts_left;
    return typeof left === "number" ? `${e.INVALID_CODE} Sisa ${left} percobaan.` : e.INVALID_CODE;
  }
  return code && code in e && code !== "generic" ? e[code as keyof typeof e] : e.generic;
}

/**
 * P9: changing the login email. The code goes to the NEW address and the email only switches
 * after it's entered (R20). Only the SUPERADMIN_EMAIL account can't.
 */
export function EmailCard({ me }: { me: MeRead }) {
  const [step, setStep] = useState<"idle" | "email" | "code">("idle");
  const [newEmail, setNewEmail] = useState("");
  const [code, setCode] = useState("");
  const [attempted, setAttempted] = useState(false);
  const [done, setDone] = useState<string | null>(null);
  const request = useRequestEmailChange();
  const verify = useVerifyEmailChange();
  const staff = me.staff_status !== "none" || me.roles.length > 0;
  const locked = me.can_change_email === false;

  const typed = newEmail.trim();
  const invalid = emailError(typed, a.newEmail, { required: true });
  const codeInvalid = /^\d{6}$/.test(code.trim()) ? undefined : t.validation.codeDigits;

  const cancel = () => {
    setStep("idle");
    setNewEmail("");
    setCode("");
    setAttempted(false);
    request.reset();
    verify.reset();
  };

  return (
    <section className="rounded-card bg-card p-6">
      <h2 className="text-xl text-navy-900">{a.email}</h2>
      <p data-testid="account-email" className="mt-2 font-semibold text-navy-900">
        {me.email}
      </p>
      <div role="status" className="mt-2 text-sm text-green-800">
        {done ? a.emailChanged(done) : null}
      </div>

      {staff && !locked ? <p className="mt-2 text-sm text-muted">{a.staffEmailNote}</p> : null}

      {locked ? (
        <p className="mt-3 text-sm text-muted">{a.mainEmail}</p>
      ) : step === "idle" ? (
        <button
          type="button"
          onClick={() => {
            setDone(null);
            setStep("email");
          }}
          className="mt-4 min-h-11 rounded-full border border-navy-900 px-6 font-semibold text-navy-900 hover:bg-white"
        >
          {a.changeEmail}
        </button>
      ) : step === "email" ? (
        <form
          noValidate
          className="mt-4 flex flex-col gap-4"
          onSubmit={(e) => {
            e.preventDefault();
            if (invalid) return setAttempted(true);
            request.mutate(typed, { onSuccess: () => setStep("code") });
          }}
        >
          <ShopField
            id="new-email"
            label={a.newEmail}
            required
            error={attempted ? invalid : undefined}
          >
            <input
              {...fieldAria("new-email", attempted ? invalid : undefined)}
              type="email"
              inputMode="email"
              autoComplete="email"
              maxLength={200}
              value={newEmail}
              onChange={(e) => {
                request.reset();
                setNewEmail(e.target.value);
              }}
              className={inputCls}
            />
          </ShopField>
          {request.isError ? (
            <p role="alert" className="text-sm text-red-700">
              {message(request.error)}
            </p>
          ) : null}
          <div className="flex flex-wrap gap-3">
            <button
              type="submit"
              disabled={request.isPending}
              className="min-h-12 rounded-full bg-sun-400 px-7 font-semibold text-navy-900 hover:bg-sun-500 disabled:opacity-60"
            >
              {request.isPending ? a.sendingCode : a.sendCode}
            </button>
            <button type="button" onClick={cancel} className="min-h-12 px-4 underline">
              {a.cancel}
            </button>
          </div>
        </form>
      ) : (
        <form
          noValidate
          className="mt-4 flex flex-col gap-4"
          onSubmit={(e) => {
            e.preventDefault();
            if (codeInvalid) return setAttempted(true);
            verify.mutate(
              { newEmail: typed, code: code.trim() },
              {
                onSuccess: (updated) => {
                  setDone(updated.email);
                  cancel();
                },
              },
            );
          }}
        >
          <p className="text-sm text-navy-700">{a.codeSentTo(typed)}</p>
          <ShopField
            id="email-code"
            label={a.code}
            required
            error={attempted ? codeInvalid : undefined}
          >
            <input
              {...fieldAria("email-code", attempted ? codeInvalid : undefined)}
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              value={code}
              onChange={(e) => {
                verify.reset();
                setCode(e.target.value.replace(/\D/g, ""));
              }}
              className={`${inputCls} max-w-48 text-center font-mono text-2xl tracking-[0.4em]`}
            />
          </ShopField>
          {verify.isError ? (
            <p role="alert" className="text-sm text-red-700">
              {message(verify.error)}
            </p>
          ) : null}
          <p className="text-sm text-muted">{a.codeNotArrived}</p>
          <div className="flex flex-wrap gap-3">
            <button
              type="submit"
              disabled={verify.isPending}
              className="min-h-12 rounded-full bg-sun-400 px-7 font-semibold text-navy-900 hover:bg-sun-500 disabled:opacity-60"
            >
              {verify.isPending ? a.confirming : a.confirm}
            </button>
            <button type="button" onClick={cancel} className="min-h-12 px-4 underline">
              {a.cancel}
            </button>
          </div>
        </form>
      )}
    </section>
  );
}
