import type { MediaRead } from "~/api/generated/api";
import { CookieSettingsButton } from "~/components/analytics/StorefrontAnalytics";
import { BrandLogo } from "~/components/brand/BrandLogo";
import type { Brand } from "~/lib/brand";

// M0 placeholder for V5. In M3 the link groups come from the `footer` menu (A13).
export function SiteFooter({
  brand,
  logo,
  cookieSettings = false,
}: {
  brand: Brand;
  logo: MediaRead | null;
  /** "Pengaturan cookie", only when GA4 is configured (D42). */
  cookieSettings?: boolean;
}) {
  return (
    <footer className="bg-navy-900 text-white">
      <div className="mx-auto max-w-6xl px-4 py-10">
        <p className="font-display text-2xl">
          <BrandLogo
            image={logo}
            name={brand.store_name}
            sizes="224px"
            className="h-12 w-auto max-w-56 object-contain"
          />
        </p>
        {brand.tagline ? <p className="mt-2 max-w-md text-white/80">{brand.tagline}</p> : null}
        <p className="mt-6 text-sm text-white/70">
          © {new Date().getFullYear()} {brand.legal_name || brand.store_name}
        </p>
        {cookieSettings ? (
          <CookieSettingsButton className="mt-2 min-h-11 text-sm text-white/70 underline hover:text-white" />
        ) : null}
      </div>
    </footer>
  );
}
