import { Link } from "react-router";

import type { MediaRead } from "~/api/generated/api";
import { CookieSettingsButton } from "~/components/analytics/StorefrontAnalytics";
import { BrandLogo } from "~/components/brand/BrandLogo";
import type { Brand } from "~/lib/brand";

const COLUMNS = [
  {
    title: "Belanja",
    links: [
      { to: "/belanja", label: "Semua produk" },
      { to: "/belanja?jenis=dog", label: "Untuk anjing" },
      { to: "/belanja?jenis=cat", label: "Untuk kucing" },
      { to: "/wishlist", label: "Wishlist" },
    ],
  },
  {
    title: "Bantuan",
    links: [
      { to: "/faq", label: "Pertanyaan umum" },
      { to: "/kebijakan-pengiriman", label: "Pengiriman & pengembalian" },
      { to: "/kontak", label: "Hubungi kami" },
      { to: "/akun/pesanan", label: "Lacak pesanan" },
    ],
  },
  {
    title: "Toko",
    links: [
      { to: "/tentang-kami", label: "Tentang kami" },
      { to: "/blog", label: "Blog" },
    ],
  },
] as const;

// The link groups move to the `footer` menu (A13) when the menu API is wired in.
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
      <div className="mx-auto grid max-w-6xl gap-10 px-4 py-14 md:grid-cols-[1.4fr_repeat(3,1fr)]">
        <div>
          <p className="font-display text-2xl">
            <BrandLogo
              image={logo}
              name={brand.store_name}
              sizes="224px"
              className="h-12 w-auto max-w-56 object-contain"
            />
          </p>
          {brand.tagline ? <p className="mt-3 max-w-xs text-white/75">{brand.tagline}</p> : null}
        </div>
        {COLUMNS.map((col) => (
          <nav key={col.title} aria-label={col.title}>
            <p className="text-sm font-semibold text-white">{col.title}</p>
            <ul className="mt-3 flex flex-col">
              {col.links.map((l) => (
                <li key={l.to}>
                  <Link
                    to={l.to}
                    className="inline-flex min-h-11 items-center text-white/75 underline-offset-4 hover:text-white hover:underline"
                  >
                    {l.label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        ))}
      </div>
      <div className="border-t border-white/10">
        <p className="mx-auto max-w-6xl px-4 py-5 text-xs text-white/60">
          © {new Date().getFullYear()} {brand.legal_name || brand.store_name}
        </p>
        {cookieSettings ? (
          <CookieSettingsButton className="mt-2 min-h-11 text-sm text-white/70 underline hover:text-white" />
        ) : null}
      </div>
    </footer>
  );
}
