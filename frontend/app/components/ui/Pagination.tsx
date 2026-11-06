import { Link } from "react-router";

import { t } from "~/i18n/id";
import { pageWindow, withParams } from "~/lib/shopParams";

/** Links, not buttons: every page has a real URL, so crawlers and "open in new tab" work (R5). */
export function Pagination({
  page,
  pages,
  params,
}: {
  page: number;
  pages: number;
  params: URLSearchParams;
}) {
  if (pages <= 1) return null;
  const href = (n: number) => {
    const qs = withParams(params, { hal: n }, true).toString();
    return qs ? `?${qs}` : "?";
  };
  const base = "inline-flex size-11 items-center justify-center rounded-full text-sm font-medium";
  return (
    <nav
      aria-label={t.shop.page}
      className="mt-10 flex flex-wrap items-center justify-center gap-1"
    >
      {page > 1 ? (
        <Link
          to={href(page - 1)}
          rel="prev"
          className={`${base} hover:bg-card`}
          aria-label={t.shop.prev}
        >
          ‹
        </Link>
      ) : null}
      {pageWindow(page, pages).map((n, i) =>
        n === "gap" ? (
          <span key={`g${i}`} aria-hidden className="px-1 text-muted">
            …
          </span>
        ) : (
          <Link
            key={n}
            to={href(n)}
            aria-label={t.shop.pageN(n)}
            aria-current={n === page ? "page" : undefined}
            className={`${base} ${n === page ? "bg-sun-400 text-navy-900" : "hover:bg-card"}`}
          >
            {n}
          </Link>
        ),
      )}
      {page < pages ? (
        <Link
          to={href(page + 1)}
          rel="next"
          className={`${base} hover:bg-card`}
          aria-label={t.shop.next}
        >
          ›
        </Link>
      ) : null}
    </nav>
  );
}
