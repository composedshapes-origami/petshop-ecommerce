import { Link } from "react-router";

import { t } from "~/i18n/id";

export function NotFound() {
  return (
    <section className="mx-auto max-w-xl px-4 py-20 text-center">
      <p className="font-display text-8xl text-navy-900">404</p>
      <h1 className="mt-4 text-3xl text-navy-900">{t.notFound.title}</h1>
      <p className="mt-3 text-muted">{t.notFound.lead}</p>
      <Link
        to="/"
        className="mt-8 inline-flex min-h-11 items-center rounded-full bg-sun-400 px-6 font-semibold text-navy-900"
      >
        {t.notFound.back}
      </Link>
    </section>
  );
}
