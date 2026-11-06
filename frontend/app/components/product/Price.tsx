import { t } from "~/i18n/id";
import { formatRupiah } from "~/lib/formatRupiah";

export function Price({
  min,
  max,
  compareAt,
  className = "",
}: {
  min: number;
  max?: number;
  compareAt?: number | null;
  className?: string;
}) {
  const range = max !== undefined && max !== min;
  return (
    <p className={`flex flex-wrap items-baseline gap-x-2 ${className}`}>
      <span className="font-semibold text-navy-900">
        {range ? t.shop.priceFrom(formatRupiah(min)) : formatRupiah(min)}
      </span>
      {compareAt && !range ? (
        <s className="text-sm text-muted" aria-label={t.shop.wasPrice(formatRupiah(compareAt))}>
          {formatRupiah(compareAt)}
        </s>
      ) : null}
    </p>
  );
}
