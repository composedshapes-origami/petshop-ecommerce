import { Link } from "react-router";

import { BlockedNotice, IosNotice } from "./PushNotices";
import { usePushDevice } from "./usePushDevice";
import { t } from "~/i18n/id";

const s = t.push;

/**
 * P8: "Kabari saya lewat notifikasi" after an order is placed (R27). Hidden when push
 * is off on the server, the browser can't do it, or this device already gets order
 * updates. The permission prompt only appears after the button is clicked.
 */
export function PushOptInCard() {
  const push = usePushDevice("customer");
  if (!push.enabled || push.support === "unsupported") return null;
  if (push.on && push.device?.categories.includes("orders")) {
    return (
      <p role="status" className="mt-6 rounded-card bg-card p-4 text-navy-900">
        {s.enabled}{" "}
        <Link to="/akun#notifikasi" className="font-semibold underline">
          {s.manage}
        </Link>
      </p>
    );
  }
  return (
    <section
      aria-labelledby="push-card-title"
      data-testid="push-opt-in"
      className="mt-6 rounded-card bg-card p-6"
    >
      <h2 id="push-card-title" className="text-xl text-navy-900">
        {s.cardTitle}
      </h2>
      <p className="mt-2 text-navy-700">{s.cardLead}</p>
      <div className="mt-4">
        {push.support === "ios-home-screen" ? (
          <IosNotice />
        ) : push.blocked ? (
          <BlockedNotice />
        ) : (
          <button
            type="button"
            disabled={push.busy}
            onClick={() =>
              void push.enable(push.on ? ["orders", ...(push.device?.categories ?? [])] : undefined)
            }
            className="min-h-12 rounded-full bg-sun-400 px-7 font-semibold text-navy-900 hover:bg-sun-500 active:scale-[0.98] disabled:opacity-50"
          >
            {push.busy ? s.enabling : s.enable}
          </button>
        )}
        {push.failed ? (
          <p role="alert" className="mt-3 text-red-700">
            {s.failed}
          </p>
        ) : null}
      </div>
    </section>
  );
}
