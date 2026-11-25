import { BlockedNotice, IosNotice } from "~/components/push/PushNotices";
import { usePushDevice } from "~/components/push/usePushDevice";
import { useDeletePushDevice } from "~/api/queries/push";
import { t } from "~/i18n/id";
import { fmtDate } from "~/lib/admin/format";

const s = t.push;

/**
 * P9 → Notifikasi (R27): turn push on for this device, a switch per category for
 * this device, and every device that gets notifications (remove any).
 */
export function PushSettings() {
  const push = usePushDevice("customer");
  const remove = useDeletePushDevice();
  if (!push.enabled) return null;
  const categories = push.config?.customer_categories ?? [];
  const mine = new Set(push.device?.categories ?? []);

  return (
    <section id="notifikasi" aria-labelledby="push-title" className="rounded-card bg-card p-6">
      <h2 id="push-title" className="text-xl text-navy-900">
        {s.sectionTitle}
      </h2>
      <p className="mt-1 text-sm text-muted">{s.sectionLead}</p>

      <div className="mt-4">
        {push.support === "ios-home-screen" ? (
          <IosNotice />
        ) : push.support === "unsupported" ? (
          <p className="text-sm text-muted">{s.unsupported}</p>
        ) : push.blocked ? (
          <BlockedNotice />
        ) : (
          <div className="flex flex-wrap items-center gap-4">
            <span className="font-semibold text-navy-900" data-testid="push-device-state">
              {push.on ? s.deviceOn : s.deviceOff}
            </span>
            {push.on ? (
              <button
                type="button"
                disabled={push.busy}
                onClick={() => void push.disable()}
                className="min-h-11 rounded-full border border-navy-900 px-5 font-semibold text-navy-900 hover:bg-white disabled:opacity-50"
              >
                {s.turnOff}
              </button>
            ) : (
              <button
                type="button"
                disabled={push.busy}
                onClick={() => void push.enable()}
                className="min-h-11 rounded-full bg-sun-400 px-5 font-semibold text-navy-900 hover:bg-sun-500 disabled:opacity-50"
              >
                {push.busy ? s.enabling : s.enable}
              </button>
            )}
          </div>
        )}
        {push.failed ? (
          <p role="alert" className="mt-3 text-red-700">
            {s.failed}
          </p>
        ) : null}
      </div>

      {push.on ? (
        <fieldset className="mt-5" disabled={push.busy}>
          <legend className="font-semibold text-navy-900">{s.categoriesTitle}</legend>
          <ul className="mt-2 flex flex-col gap-3">
            {categories.map((c) => (
              <li key={c.key}>
                <label className="flex min-h-11 cursor-pointer items-start gap-3">
                  <input
                    type="checkbox"
                    role="switch"
                    aria-checked={mine.has(c.key)}
                    checked={mine.has(c.key)}
                    onChange={(e) => {
                      const next = new Set(mine);
                      if (e.target.checked) next.add(c.key);
                      else next.delete(c.key);
                      void push.setCategories(
                        [...next].filter((k) => categories.some((x) => x.key === k)),
                      );
                    }}
                    className="mt-1 h-5 w-5 accent-navy-900"
                  />
                  <span>
                    <span className="block text-navy-900">{c.label}</span>
                    <span className="block text-sm text-muted">{s.categoryHint[c.key] ?? ""}</span>
                  </span>
                </label>
              </li>
            ))}
          </ul>
        </fieldset>
      ) : null}

      <h3 className="mt-6 font-semibold text-navy-900">{s.devicesTitle}</h3>
      {push.devices.length === 0 ? (
        <p className="mt-2 text-sm text-muted">{s.noDevices}</p>
      ) : (
        <ul className="mt-2 divide-y divide-navy-900/10" data-testid="push-devices">
          {push.devices.map((d) => (
            <li key={d.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
              <span>
                <span className="block text-navy-900">
                  {d.device_label || "Perangkat"}
                  {d.device_key === push.deviceKey ? (
                    <span className="ml-2 rounded-full bg-sun-400 px-2 py-0.5 text-xs font-semibold">
                      {s.thisDevice}
                    </span>
                  ) : null}
                </span>
                <span className="block text-sm text-muted">
                  {d.disabled ? s.disabledDevice : s.added(fmtDate(d.created_at))}
                </span>
              </span>
              <button
                type="button"
                disabled={remove.isPending}
                onClick={() =>
                  d.device_key === push.deviceKey ? void push.disable() : remove.mutate(d.id)
                }
                className="min-h-11 px-3 font-semibold text-red-700 underline"
              >
                {s.remove}
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
