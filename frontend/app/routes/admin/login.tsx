import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router";

import type { Route } from "./+types/login";
import { useMe } from "~/api/queries/auth";
import { CodeStep, EmailStep, type LoginUi } from "~/components/auth/LoginSteps";
import { ta } from "~/i18n/admin";
import { storeNameFrom } from "~/lib/meta";
import { safeNext } from "~/lib/safeNext";
import { usePublishedBrand } from "~/lib/useBrand";

export function meta({ matches }: Route.MetaArgs) {
  return [
    { title: `${ta.loginTitle} | ${storeNameFrom(matches)}` },
    { name: "robots", content: "noindex" },
  ];
}

/** Neutral look: a bad brand colour must not lock staff out (D31). */
const ui: LoginUi = {
  text: "text-zinc-900",
  muted: "text-zinc-600",
  title: "text-xl font-semibold text-zinc-900",
  input:
    "mt-2 h-11 w-full rounded-md border border-zinc-300 bg-white px-3 text-base text-zinc-900 focus-visible:outline-2 focus-visible:outline-zinc-900",
  button:
    "mt-5 inline-flex h-11 w-full items-center justify-center rounded-md bg-zinc-900 font-medium text-white hover:bg-zinc-700 disabled:opacity-50",
  link: "min-h-11 font-medium text-zinc-900 underline disabled:text-zinc-400 disabled:no-underline",
  linkQuiet: "min-h-11 text-zinc-600 underline",
};

type Step = { kind: "email" } | { kind: "code"; email: string };

/**
 * /admin/masuk (D25): registered email, then a 6-digit code. Only active staff
 * get a code; everyone else sees the same screen and receives nothing, so
 * the copy never says whether an email is registered.
 */
export default function AdminLogin() {
  const [params] = useSearchParams();
  const raw = params.get("next");
  const next = raw?.startsWith("/admin") ? safeNext(raw, "/admin") : "/admin";
  const navigate = useNavigate();
  const me = useMe();
  const { brand } = usePublishedBrand();
  const [step, setStep] = useState<Step>({ kind: "email" });
  const [resendAt, setResendAt] = useState(0);

  // Already in an admin session (e.g. back button): go on. A shop session stays here.
  const inAdmin = me.data?.admin_session === true;
  useEffect(() => {
    if (inAdmin) void navigate(next, { replace: true });
  }, [inAdmin, next, navigate]);

  return (
    <div className="admin-shell font-admin flex min-h-dvh items-center justify-center bg-zinc-50 p-4">
      <main className="w-full max-w-sm rounded-lg border border-zinc-200 bg-white p-6 md:p-8">
        <p className="text-sm text-zinc-500">{brand.store_name}</p>
        <h1 className="mb-4 text-2xl font-semibold text-zinc-900">{ta.loginTitle}</h1>
        {step.kind === "email" ? (
          <EmailStep
            ui={ui}
            scope="admin"
            lead={ta.loginLead}
            onSent={(email, wait) => {
              setResendAt(Date.now() + wait * 1000);
              setStep({ kind: "code", email });
            }}
          />
        ) : (
          <>
            <CodeStep
              ui={ui}
              scope="admin"
              email={step.email}
              resendAt={resendAt}
              onResent={(wait) => setResendAt(Date.now() + wait * 1000)}
              onChangeEmail={() => setStep({ kind: "email" })}
              onVerified={() => void navigate(next, { replace: true })}
            />
            <p className="mt-4 text-xs text-zinc-500">{ta.loginNoEmail}</p>
          </>
        )}
      </main>
    </div>
  );
}
