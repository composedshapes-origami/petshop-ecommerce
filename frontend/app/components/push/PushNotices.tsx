import { t } from "~/i18n/id";

const s = t.push;

/** "Diblokir di browser" with how to unblock (R27 acceptance). */
export function BlockedNotice() {
  return (
    <div role="status" className="rounded-xl bg-red-50 p-4 text-sm text-red-800">
      <p className="font-semibold">{s.blocked}</p>
      <p className="mt-1">{s.blockedHow}</p>
    </div>
  );
}

/** iOS Safari outside a Home Screen app: explain the step, never ask (R27, D46). */
export function IosNotice() {
  return (
    <div role="status" className="rounded-xl bg-white/70 p-4 text-sm text-navy-900">
      <p className="font-semibold">{s.iosTitle}</p>
      <p className="mt-1">{s.iosHow}</p>
    </div>
  );
}
