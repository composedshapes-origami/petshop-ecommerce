import { useEffect, useId, useRef, useState } from "react";
import { Link, NavLink, useLocation } from "react-router";

import type { MediaRead } from "~/api/generated/api";
import { BrandLogo } from "~/components/brand/BrandLogo";
import { SearchOverlay } from "~/components/layout/SearchOverlay";
import { t } from "~/i18n/id";
import { useWishlist } from "~/api/queries/wishlist";
import { useCartCount } from "~/api/queries/cart";
import { useSession } from "~/stores/session";

// M0 placeholder for V3. In M3 the items come from the `header` menu (A13), rendered
// server-side with usednd-menu's buildTree() (D19).
const NAV = [
  { to: "/", label: t.nav.home },
  { to: "/belanja", label: t.nav.shop },
  { to: "/tentang-kami", label: t.nav.about },
  { to: "/blog", label: t.nav.blog },
  { to: "/kontak", label: t.nav.contact },
] as const;

export function SiteHeader({ storeName, logo }: { storeName: string; logo: MediaRead | null }) {
  const count = useCartCount();
  const { count: saved } = useWishlist();
  const loggedIn = useSession((s) => s.status === "authenticated");
  return (
    <header className="sticky top-0 z-40 border-b border-navy-900/10 bg-white/80 backdrop-blur-xl">
      <div className="relative mx-auto flex h-16 max-w-6xl items-center gap-2 px-4 md:gap-6">
        <MobileMenu />
        <Link to="/" className="shrink-0 font-display text-2xl font-bold text-navy-900">
          <BrandLogo
            image={logo}
            name={storeName}
            sizes="192px"
            className="h-16 w-auto max-w-48 object-contain"
          />
        </Link>
        <nav aria-label="Utama" className="hidden flex-1 md:block">
          <ul className="flex gap-7">
            {NAV.map((item) => (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  end
                  className={({ isActive }) =>
                    `text-sm ${isActive ? "font-semibold text-navy-900" : "text-muted hover:text-navy-900"}`
                  }
                >
                  {item.label}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>
        <div className="ml-auto">
          <SearchOverlay />
        </div>
        <Link
          to="/wishlist"
          className="relative inline-flex size-11 items-center justify-center rounded-full hover:bg-card"
          aria-label={`${t.wishlist.title} (${saved})`}
        >
          <svg
            aria-hidden
            viewBox="0 0 24 24"
            className="size-6 fill-none stroke-navy-900 stroke-2"
          >
            <path d="M12 21s-8-5.2-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 10c0 5.8-8 11-8 11z" />
          </svg>
          {saved > 0 ? (
            <span
              data-testid="wishlist-count"
              className="absolute -top-0.5 -right-0.5 min-w-5 rounded-full bg-red-600 px-1 text-center text-xs leading-5 font-semibold text-white"
            >
              {saved}
            </span>
          ) : null}
        </Link>
        <Link
          to={loggedIn ? "/akun" : "/masuk"}
          className="inline-flex size-11 items-center justify-center rounded-full hover:bg-card"
          aria-label={loggedIn ? t.nav.account : t.nav.login}
          data-testid="account-link"
        >
          <svg
            aria-hidden
            viewBox="0 0 24 24"
            className="size-6 fill-none stroke-navy-900 stroke-2"
          >
            <circle cx="12" cy="8" r="4" />
            <path d="M4 21a8 8 0 0 1 16 0" />
          </svg>
        </Link>
        <Link
          to="/keranjang"
          className="relative inline-flex size-11 items-center justify-center rounded-full hover:bg-card"
          aria-label={`${t.nav.cart} (${count})`}
        >
          <svg
            aria-hidden
            viewBox="0 0 24 24"
            className="size-6 fill-none stroke-navy-900 stroke-2"
          >
            <path d="M3 4h2l2.4 11.2a1 1 0 0 0 1 .8h9.2a1 1 0 0 0 1-.8L20 8H6" />
            <circle cx="9" cy="20" r="1.5" />
            <circle cx="17" cy="20" r="1.5" />
          </svg>
          {count > 0 ? (
            <span
              data-testid="cart-count"
              className="absolute -top-0.5 -right-0.5 min-w-5 rounded-full bg-red-600 px-1 text-center text-xs leading-5 font-semibold text-white"
            >
              {count}
            </span>
          ) : null}
        </Link>
      </div>
    </header>
  );
}

/** V3 on phones: the main nav folds into a hamburger left of the logo. */
export function MobileMenu() {
  // Open belongs to one location: following a link (or Back) closes it without an effect.
  const { key } = useLocation();
  const [openAt, setOpenAt] = useState<string | null>(null);
  const open = openAt === key;
  const setOpen = (next: boolean) => setOpenAt(next ? key : null);
  const panelId = useId();
  const button = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLElement>(null);

  useEffect(() => {
    if (!open) return;
    panel.current?.querySelector("a")?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      setOpenAt(null);
      button.current?.focus();
    };
    const onPointer = (e: PointerEvent) => {
      const target = e.target as Node;
      if (!panel.current?.contains(target) && !button.current?.contains(target)) setOpenAt(null);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("pointerdown", onPointer);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("pointerdown", onPointer);
    };
  }, [open]);

  return (
    <div className="md:hidden">
      <button
        ref={button}
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        aria-label={open ? t.nav.closeMenu : t.nav.openMenu}
        data-testid="menu-button"
        onClick={() => setOpen(!open)}
        className="-ml-2 inline-flex size-11 items-center justify-center rounded-full hover:bg-card"
      >
        <svg aria-hidden viewBox="0 0 24 24" className="size-6 fill-none stroke-navy-900 stroke-2">
          {open ? (
            <path d="M6 6l12 12M18 6L6 18" strokeLinecap="round" />
          ) : (
            <path d="M4 7h16M4 12h16M4 17h16" strokeLinecap="round" />
          )}
        </svg>
      </button>
      <nav
        ref={panel}
        id={panelId}
        aria-label="Menu"
        hidden={!open}
        className="absolute inset-x-0 top-full border-b border-navy-900/10 bg-white shadow-lg"
      >
        <ul className="mx-auto flex max-w-6xl flex-col px-4 py-2">
          {NAV.map((item) => (
            <li key={item.to}>
              <NavLink
                to={item.to}
                end
                className={({ isActive }) =>
                  `flex min-h-12 items-center rounded-lg px-3 text-base ${isActive ? "bg-card font-semibold text-navy-900" : "text-navy-900 hover:bg-card"}`
                }
              >
                {item.label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  );
}
