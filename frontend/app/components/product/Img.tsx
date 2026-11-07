import type { ProductImageRead } from "~/api/generated/api";

/** `{"400": url}` → `url 400w`, smallest first. */
export function srcSetOf(urls: Record<string, string>): string {
  return Object.entries(urls)
    .sort(([a], [b]) => Number(a) - Number(b))
    .map(([w, url]) => `${url} ${w}w`)
    .join(", ");
}

/** The one image component for products (coding_style.md): srcset, sizes, lazy, required alt. */
export function ProductImage({
  image,
  alt,
  sizes,
  priority = false,
  className = "",
}: {
  image: ProductImageRead | null | undefined;
  alt: string;
  sizes: string;
  priority?: boolean;
  className?: string;
}) {
  if (!image || !image.src) {
    return (
      <div
        role="img"
        aria-label={alt}
        className={`flex aspect-square items-center justify-center bg-card text-navy-700/40 ${className}`}
      >
        <svg aria-hidden viewBox="0 0 24 24" className="size-1/4 fill-current">
          <circle cx="6" cy="10" r="2" />
          <circle cx="10" cy="6" r="2" />
          <circle cx="14" cy="6" r="2" />
          <circle cx="18" cy="10" r="2" />
          <path d="M12 11c-3 0-5 3-5 5 0 2 2 3 5 3s5-1 5-3c0-2-2-5-5-5z" />
        </svg>
      </div>
    );
  }
  return (
    <img
      src={image.src}
      srcSet={srcSetOf(image.urls) || undefined}
      sizes={sizes}
      alt={image.alt || alt}
      width={800}
      height={800}
      loading={priority ? "eager" : "lazy"}
      fetchPriority={priority ? "high" : undefined}
      decoding="async"
      className={`aspect-square object-cover ${className}`}
    />
  );
}
