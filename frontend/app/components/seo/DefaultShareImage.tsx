/**
 * `public/og-image.jpg` and its real pixel size. Update both if the file changes. A 1200×630
 * JPEG made from `og-image.webp` (the original): link-preview crawlers, WhatsApp especially,
 * may skip large or WebP images, so keep it under 300 KB.
 */
export const SHARE_IMAGE = {
  path: "/og-image.jpg",
  type: "image/jpeg",
  width: 1200,
  height: 630,
} as const;

/**
 * The site-wide Open Graph image, for link previews. It goes AFTER `<Meta />`: a page with its
 * own `og:image` (product, blog post) comes first and wins; every other page gets this one.
 * Crawlers need an absolute URL, so nothing renders without the origin.
 */
export function DefaultShareImage({ origin, alt }: { origin: string | undefined; alt: string }) {
  if (!origin) return null;
  const url = `${origin}${SHARE_IMAGE.path}`;
  return (
    <>
      <meta property="og:image" content={url} />
      <meta property="og:image:type" content={SHARE_IMAGE.type} />
      <meta property="og:image:width" content={String(SHARE_IMAGE.width)} />
      <meta property="og:image:height" content={String(SHARE_IMAGE.height)} />
      <meta property="og:image:alt" content={alt} />
      <meta name="twitter:card" content="summary_large_image" />
    </>
  );
}
