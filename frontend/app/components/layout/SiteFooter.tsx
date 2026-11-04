import { t } from "~/i18n/id";

// M0 placeholder for V5. In M3 the link groups come from the `footer` menu (A13).
export function SiteFooter() {
  return (
    <footer className="bg-navy-900 text-white">
      <div className="mx-auto max-w-6xl px-4 py-10">
        <p className="font-display text-2xl">{t.brand}</p>
        <p className="mt-6 text-sm text-white/70">
          © {new Date().getFullYear()} {t.brand}
        </p>
      </div>
    </footer>
  );
}
