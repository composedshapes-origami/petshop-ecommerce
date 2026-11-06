import { Link } from "react-router";

import { t } from "~/i18n/id";

export interface Crumb {
  label: string;
  to?: string;
}

/** V4: big centered title + breadcrumb on the aqua wave, on every inner page. */
export function PageHero({ title, crumbs }: { title: string; crumbs: Crumb[] }) {
  return (
    <section className="hero-wave pb-16 text-center md:pb-20">
      <div className="mx-auto max-w-6xl px-4 pt-10 md:pt-14">
        <h1 className="text-3xl text-navy-900 md:text-5xl">{title}</h1>
        <nav aria-label={t.shop.breadcrumb} className="mt-3 text-sm text-navy-700">
          <ol className="flex flex-wrap items-center justify-center gap-x-2">
            <li>
              <Link to="/" className="underline-offset-2 hover:underline">
                {t.nav.home}
              </Link>
            </li>
            {crumbs.map((c, i) => (
              <li key={c.label} className="flex gap-2">
                <span aria-hidden>/</span>
                {c.to && i < crumbs.length - 1 ? (
                  <Link to={c.to} className="underline-offset-2 hover:underline">
                    {c.label}
                  </Link>
                ) : (
                  <span aria-current="page" className="font-medium">
                    {c.label}
                  </span>
                )}
              </li>
            ))}
          </ol>
        </nav>
      </div>
    </section>
  );
}
