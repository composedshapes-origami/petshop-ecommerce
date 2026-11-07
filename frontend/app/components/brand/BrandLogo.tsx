import type { MediaRead } from "~/api/generated/api";
import { srcSetOf } from "~/components/product/Img";

/**
 * An uploaded brand logo (A17, D31), or the store name as text when none is set.
 * `width` and `height` come from the image itself to prevent layout shift.
 */
export function BrandLogo({
  image,
  name,
  sizes,
  className,
}: {
  image: MediaRead | null;
  name: string;
  /** The largest width it's shown at, e.g. "192px". */
  sizes: string;
  className: string;
}) {
  if (!image) return <>{name}</>;
  return (
    <img
      src={image.src}
      srcSet={srcSetOf(image.urls) || undefined}
      sizes={sizes}
      alt={name}
      width={image.width}
      height={image.height}
      decoding="async"
      className={className}
    />
  );
}
