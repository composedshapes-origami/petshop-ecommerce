import { useEffect, useLayoutEffect, useSyncExternalStore } from "react";
import { useLocation, useRouteLoaderData } from "react-router";

import { t } from "~/i18n/id";
import {
  configureAnalytics,
  readConsent,
  resetConsent,
  setConsent,
  subscribeConsent,
  type Consent,
} from "~/lib/analytics";
import { captureAttribution } from "~/lib/attribution";

const c = t.consent;

/** The GA4 measurement ID from the root loader (`GA_MEASUREMENT_ID`), or null. */
export function useGaId(): string | null {
  const data = useRouteLoaderData("root") as { gaId?: string | null } | undefined;
  return data?.gaId ?? null;
}

/**
 * Storefront only (the admin never mounts it, D42). On every navigation it keeps
 * the ad link's first touch (R26, no consent needed). After "Terima", GA's own
 * enhanced measurement counts the page views (D42). Without an ID there is no
 * banner and no GA.
 */
export function StorefrontAnalytics() {
  const gaId = useGaId();
  const location = useLocation();
  // null on the server: SSR HTML never has the banner, so hydration matches.
  const consent = useSyncExternalStore<Consent | "unset" | null>(
    subscribeConsent,
    () => readConsent() ?? "unset",
    () => null,
  );

  // A layout effect runs before every page's passive effects (children's included), so
  // gtag is ready when the payment page checks for `purchase` on its first render.
  useLayoutEffect(() => {
    configureAnalytics(gaId);
  }, [gaId]);

  useEffect(() => {
    captureAttribution(window.location.href);
  }, [location.key]);

  if (!gaId || consent !== "unset") return null;
  const choose = (choice: Consent) => setConsent(choice);
  return (
    <section
      aria-label={c.label}
      className="fixed inset-x-0 bottom-0 z-50 border-t border-navy-900/15 bg-white p-4 shadow-[0_-4px_16px_rgb(0_0_0/0.08)] md:inset-x-auto md:right-4 md:bottom-4 md:max-w-md md:rounded-card md:border"
    >
      <p className="text-sm text-ink">{c.text}</p>
      <div className="mt-3 flex gap-3">
        <button
          type="button"
          onClick={() => choose("granted")}
          className="min-h-11 flex-1 rounded-full bg-navy-900 px-5 font-semibold text-white hover:bg-navy-950"
        >
          {c.accept}
        </button>
        <button
          type="button"
          onClick={() => choose("denied")}
          className="min-h-11 flex-1 rounded-full border border-navy-900 px-5 font-semibold text-navy-900"
        >
          {c.reject}
        </button>
      </div>
    </section>
  );
}

/** Footer link: forget the choice and show the banner again (UU PDP: consent can be withdrawn). */
export function CookieSettingsButton({ className }: { className?: string }) {
  return (
    <button type="button" className={className} onClick={resetConsent}>
      {c.settings}
    </button>
  );
}
