import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router";

import type { Route } from "./+types/login";
import { cartKeys, mergeGuestCart } from "~/api/queries/cart";
import { mergeGuestWishlist, wishlistKeys } from "~/api/queries/wishlist";
import { CodeStep, EmailStep, shopLoginUi } from "~/components/auth/LoginSteps";
import { t } from "~/i18n/id";
import { storeNameFrom } from "~/lib/meta";
import { safeNext } from "~/lib/safeNext";
import { useCartNotice } from "~/stores/cartNotice";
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
  const [merging, setMerging] = useState(false);
  const queryClient = useQueryClient();
  const setNotice = useCartNotice((s) => s.set);

  // R12, D7: the guest cart goes into the account before we move on, so nothing is lost.
  async function finish() {
    setMerging(true);
    const res = await mergeGuestCart();
    await mergeGuestWishlist();
    setNotice(res.adjustments, !res.ok);
    await queryClient.invalidateQueries({ queryKey: cartKeys.all });
    await queryClient.invalidateQueries({ queryKey: wishlistKeys.all });
    void navigate(next, { replace: true });
  }

  // Already logged in (e.g. back button after login): go on.
  useEffect(() => {
    if (status === "authenticated" && !merging && step.kind === "email") {
      void navigate(next, { replace: true });
    }
  }, [status, next, navigate, merging, step.kind]);

  return (
    <>
      <section className="hero-wave pb-20 text-center">
        <h1 className="pt-14 text-4xl text-navy-900 md:text-5xl">{t.auth.title}</h1>
      </section>
      <section className="mx-auto max-w-md px-4 py-10">
        <div className="rounded-card bg-card p-6 md:p-8">
          {step.kind === "email" ? (
            <EmailStep
              ui={shopLoginUi}
              lead={t.auth.lead}
              onSent={(email, wait) => {
                setResendAt(Date.now() + wait * 1000);
                setStep({ kind: "code", email });
              }}
            />
          ) : (
            <CodeStep
              ui={shopLoginUi}
              email={step.email}
              resendAt={resendAt}
              onResent={(wait) => setResendAt(Date.now() + wait * 1000)}
              onChangeEmail={() => setStep({ kind: "email" })}
              onVerified={() => void finish()}
            />
          )}
        </div>
      </section>
    </>
  );
}
