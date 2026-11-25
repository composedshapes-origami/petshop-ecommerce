import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import {
  isRouteErrorResponse,
  Links,
  Meta,
  Outlet,
  Scripts,
  ScrollRestoration,
  useRouteLoaderData,
  type LinksFunction,
} from "react-router";

import type { Route } from "./+types/root";
import { NotFound } from "./components/layout/NotFound";
import { BrandStyle } from "./components/brand/BrandStyle";
import { DefaultShareImage } from "./components/seo/DefaultShareImage";
import { api, refreshSession } from "./api/client";
import { fetchPublishedBrand } from "./api/queries/brand";
import { gaIdFrom } from "./lib/analytics";
import { brandFontFiles, logosOf, normalizeBrand } from "./lib/brand";
import { useNonce } from "./lib/nonce";
import { siteVerificationFrom } from "./lib/seo";
import { usePublishedBrand } from "./lib/useBrand";
import { useGuestCart } from "./stores/guestCart";
import { useGuestWishlist } from "./stores/guestWishlist";
import "./styles/theme.css";

export const links: LinksFunction = () => [{ rel: "manifest", href: "/manifest.webmanifest" }];

/**
 * The published store brand (A17, D31), on every SSR request. If the API is
 * down the page still renders, with the theme.css defaults (never a 500).
 * `gaId` is the GA4 measurement ID from the server's env (D42); null when unset
 * or malformed, and then the storefront loads no analytics at all.
 * `siteVerification` is the Google Search Console token from store settings (A11, M3).
 */
export async function loader({ request }: Route.LoaderArgs) {
  const [published, settings] = await Promise.all([
    fetchPublishedBrand(),
    api.content.contentGetSettings().catch((err: unknown) => {
      console.error("settings: no verification tag this time", err);
      return null;
    }),
  ]);
  return {
    siteVerification: siteVerificationFrom(settings?.google_site_verification),
    brand: normalizeBrand(published?.data),
    logos: logosOf(published),
    brandVersion: published?.version ?? null,
    gaId: gaIdFrom(process.env.GA_MEASUREMENT_ID),
    origin: new URL(request.url).origin, // https behind Render and Caddy (TRUST_PROXY)
  };
}

// The brand changes rarely; a full page load picks up a new one (D29).
export const shouldRevalidate = () => false;

export function Layout({ children }: { children: ReactNode }) {
  const { brand } = usePublishedBrand();
  const nonce = useNonce(); // CSP (D30): React Router's inline scripts need it
  const root = useRouteLoaderData<typeof loader>("root");
  return (
    <html lang="id">
      <head>
        <meta charSet="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <meta name="theme-color" content={brand.colors.navy_900} />
        {root?.siteVerification ? (
          <meta name="google-site-verification" content={root.siteVerification} />
        ) : null}
        <Meta />
        <DefaultShareImage origin={root?.origin} alt={brand.store_name} />
        {brandFontFiles(brand).map((href) => (
          <link key={href} rel="preload" href={href} as="font" type="font/woff2" crossOrigin="" />
        ))}
        <Links />
        <BrandStyle brand={brand} />
      </head>
      <body className="min-h-dvh bg-white antialiased">
        {children}
        <ScrollRestoration nonce={nonce} />
        <Scripts nonce={nonce} />
      </body>
    </html>
  );
}

export default function App() {
  // One QueryClient per browser session; SSR loaders create their own per request.
  const [queryClient] = useState(
    () => new QueryClient({ defaultOptions: { queries: { staleTime: 30_000 } } }),
  );

  // The guest cart lives in localStorage; load it after mount so SSR HTML matches (D7).
  // Restore the login from the refresh cookie, if any (D17). Status goes
  // "unknown" → "authenticated" or "anonymous".
  useEffect(() => {
    void useGuestCart.persist.rehydrate();
    void useGuestWishlist.persist.rehydrate();
    void refreshSession();
  }, []);

  // Storefront chrome lives in routes/shop-layout.tsx, the admin's in routes/admin/layout.tsx.
  return (
    <QueryClientProvider client={queryClient}>
      <Outlet />
    </QueryClientProvider>
  );
}

export function ErrorBoundary({ error }: Route.ErrorBoundaryProps) {
  if (isRouteErrorResponse(error) && error.status === 404) return <NotFound />;
  const detail = import.meta.env.DEV && error instanceof Error ? error.stack : undefined;
  return (
    <main className="mx-auto max-w-3xl px-4 py-16">
      <h1 className="text-3xl">Terjadi kesalahan</h1>
      {detail ? <pre className="mt-4 overflow-x-auto text-sm">{detail}</pre> : null}
    </main>
  );
}
