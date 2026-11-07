import { Link, Outlet } from "react-router";

import { BrandStyle } from "~/components/brand/BrandStyle";
import { SiteFooter } from "~/components/layout/SiteFooter";
import { SiteHeader } from "~/components/layout/SiteHeader";
import { t } from "~/i18n/id";
import { useActiveBrand } from "~/lib/useBrand";

/** Storefront chrome: header, footer, and the staff-only brand preview (D31). */
export default function ShopLayout() {
  const { brand, logos, previewing } = useActiveBrand();
  return (
    <div className="flex min-h-dvh flex-col">
      {previewing ? (
        <>
          <BrandStyle brand={brand} id="brand-preview" />
          <div
            role="status"
            className="bg-navy-950 px-4 py-2 text-center text-sm font-medium text-white"
          >
            {t.brandPreview.banner}{" "}
            <Link to="/admin/branding" className="underline">
              {t.brandPreview.back}
            </Link>
          </div>
        </>
      ) : null}
      <SiteHeader storeName={brand.store_name} logo={logos.logo} />
      <main className="flex-1">
        <Outlet />
      </main>
      <SiteFooter brand={brand} logo={logos.logo_inverse} />
    </div>
  );
}
