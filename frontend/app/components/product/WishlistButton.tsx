import { t } from "~/i18n/id";
import { useGuestWishlist } from "~/stores/guestWishlist";

/** The heart on cards and the product page (P16, R7). */
export function WishlistButton({
  productId,
  className = "",
}: {
  productId: string;
  className?: string;
}) {
  const saved = useGuestWishlist((s) => s.ids.includes(productId));
  const toggle = useGuestWishlist((s) => s.toggle);
  return (
    <button
      type="button"
      onClick={() => toggle(productId)}
      aria-pressed={saved}
      aria-label={saved ? t.wishlist.remove : t.wishlist.add}
      className={`inline-flex size-11 items-center justify-center rounded-full bg-white/90 shadow-sm hover:bg-white focus-visible:outline-2 focus-visible:outline-navy-900 ${className}`}
    >
      <svg
        aria-hidden
        viewBox="0 0 24 24"
        className={`size-6 stroke-2 ${saved ? "fill-red-600 stroke-red-600" : "fill-none stroke-navy-900"}`}
      >
        <path d="M12 21s-8-5.2-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 10c0 5.8-8 11-8 11z" />
      </svg>
    </button>
  );
}
