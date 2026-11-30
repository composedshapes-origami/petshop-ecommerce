import * as Dialog from "@radix-ui/react-dialog";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router";

import { useSuggestions } from "~/api/queries/catalog";
import { ProductImage } from "~/components/product/Img";
import { Price } from "~/components/product/Price";
import { t } from "~/i18n/id";

/** P19: opened from the header search icon. Radix handles focus trap, Esc and scroll lock. */
export function SearchOverlay() {
  const [open, setOpen] = useState(false);
  const [term, setTerm] = useState("");
  const [debounced, setDebounced] = useState("");
  const navigate = useNavigate();
  const { data, isError, isFetching } = useSuggestions(debounced);

  useEffect(() => {
    const id = setTimeout(() => setDebounced(term), 250);
    return () => clearTimeout(id);
  }, [term]);

  const q = term.trim();
  const close = () => setOpen(false);

  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Trigger asChild>
        <button
          type="button"
          aria-label={t.search.open}
          className="inline-flex size-11 items-center justify-center rounded-full hover:bg-card"
        >
          <svg
            aria-hidden
            viewBox="0 0 24 24"
            className="size-6 fill-none stroke-navy-900 stroke-2"
          >
            <circle cx="11" cy="11" r="7" />
            <path d="m20 20-3.5-3.5" />
          </svg>
        </button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-navy-950/60" />
        <Dialog.Content
          aria-describedby={undefined}
          className="fixed inset-x-0 top-0 z-50 max-h-dvh overflow-y-auto bg-white p-4 shadow-xl md:inset-x-auto md:top-16 md:left-1/2 md:w-full md:max-w-2xl md:-translate-x-1/2 md:rounded-card"
        >
          <div className="flex items-center justify-between">
            <Dialog.Title className="font-display text-xl text-navy-900">
              {t.search.title}
            </Dialog.Title>
            <Dialog.Close
              aria-label={t.search.close}
              className="inline-flex size-11 items-center justify-center rounded-full hover:bg-card"
            >
              <span aria-hidden className="text-2xl">
                ×
              </span>
            </Dialog.Close>
          </div>
          <form
            role="search"
            className="mt-2 flex gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              if (q.length < 1) return;
              close();
              void navigate(`/belanja?q=${encodeURIComponent(q)}`);
            }}
          >
            <input
              autoFocus
              type="search"
              value={term}
              onChange={(e) => setTerm(e.target.value)}
              placeholder={t.search.placeholder}
              aria-label={t.search.title}
              maxLength={100}
              className="h-12 min-w-0 flex-1 rounded-full border border-navy-700/40 px-5"
            />
            <button
              type="submit"
              className="min-h-12 rounded-full bg-sun-400 px-5 font-semibold text-navy-900"
            >
              {t.search.open}
            </button>
          </form>

          <div aria-live="polite" className="mt-4 min-h-24">
            {q.length < 2 ? (
              <p className="text-sm text-muted">{t.search.minChars}</p>
            ) : isError ? (
              <p role="alert" className="text-red-700">
                {t.search.error}
              </p>
            ) : data && debounced.trim() === q ? (
              data.items.length === 0 ? (
                <p>{t.search.none(q)}</p>
              ) : (
                <>
                  <ul className="flex flex-col">
                    {data.items.map((p) => (
                      <li key={p.id}>
                        <Link
                          to={`/produk/${p.slug}`}
                          onClick={close}
                          className="flex items-center gap-3 rounded-lg p-2 hover:bg-card"
                        >
                          <ProductImage
                            image={p.cover}
                            alt={p.name}
                            sizes="64px"
                            className="size-16 rounded-lg"
                          />
                          <span className="min-w-0 flex-1">
                            <span className="block truncate font-medium text-navy-900">
                              {p.name}
                            </span>
                            <Price
                              min={p.min_price}
                              max={p.max_price}
                              compareAt={p.compare_at_price}
                              className="text-sm"
                            />
                          </span>
                        </Link>
                      </li>
                    ))}
                  </ul>
                  {data.total > data.items.length ? (
                    <Link
                      to={`/belanja?q=${encodeURIComponent(q)}`}
                      onClick={close}
                      className="mt-2 inline-block min-h-11 font-medium underline"
                    >
                      {t.search.seeAll(q)}
                    </Link>
                  ) : null}
                </>
              )
            ) : (
              <p className="text-sm text-muted">{isFetching ? "…" : ""}</p>
            )}
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
