import type { Brand } from "~/lib/brand";

// M0 placeholder for V5. In M3 the link groups come from the `footer` menu (A13).
export function SiteFooter({ brand }: { brand: Brand }) {
  return (
    <footer className="bg-navy-900 text-white">
      <div className="mx-auto max-w-6xl px-4 py-10">
        <p className="font-display text-2xl">{brand.store_name}</p>
        {brand.tagline ? <p className="mt-2 max-w-md text-white/80">{brand.tagline}</p> : null}
        <p className="mt-6 text-sm text-white/70">
          © {new Date().getFullYear()} {brand.legal_name || brand.store_name}
        </p>
      </div>
    </footer>
  );
}
