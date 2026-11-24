import type { MediaRead } from "~/api/generated/api";
import { srcSetOf } from "~/components/product/Img";

/**
 * The Beranda hero photo (A11), server-rendered. It's the page's LCP image, so it
 * loads eagerly with high priority. Without one the hero stays plain.
 */
export function HeroPhoto({ image, alt }: { image: MediaRead | null; alt: string }) {
  if (!image) return null;
  return (
    <img
      src={image.src}
      srcSet={srcSetOf(image.urls) || undefined}
      sizes="(min-width: 1152px) 1120px, calc(100vw - 2rem)"
      alt={alt}
      width={image.width}
      height={image.height}
      fetchPriority="high"
      decoding="async"
      className="mt-12 aspect-[4/3] w-full rounded-card object-cover sm:aspect-[16/9] lg:aspect-[21/9]"
    />
  );
}
