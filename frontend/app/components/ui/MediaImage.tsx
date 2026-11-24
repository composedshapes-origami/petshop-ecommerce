import type { MediaRead } from "~/api/generated/api";

/** Blog and banner pictures: srcset, sizes, lazy, real width and height (no layout shift). */
export function MediaImage({
  media,
  alt,
  sizes,
  priority = false,
  className = "",
}: {
  media: MediaRead;
  alt: string;
  sizes: string;
  priority?: boolean;
  className?: string;
}) {
  const srcSet = Object.entries(media.urls)
    .sort(([a], [b]) => Number(a) - Number(b))
    .map(([w, url]) => `${url} ${w}w`)
    .join(", ");
  return (
    <img
      src={media.src}
      srcSet={srcSet || undefined}
      sizes={sizes}
      alt={media.alt || alt}
      width={media.width}
      height={media.height}
      loading={priority ? "eager" : "lazy"}
      fetchPriority={priority ? "high" : undefined}
      decoding="async"
      className={className}
    />
  );
}
