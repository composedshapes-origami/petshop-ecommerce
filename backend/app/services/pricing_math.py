"""Marketplace selling-price maths (R23, D16, D40). Pure integer rupiah, no I/O.

Most platform fees are a percentage of the price, so the price is worked
backwards rather than added up. With V = seller voucher, F = every fixed Rp
cost, r = the sum of the percentage rates and N = what must be left over:

    price = V + (N + F) / (1 - r)       when percentages are charged on price - V (Shopee)
    price = (N + F + V) / (1 - r)       when they are charged on the full price

rounded up to whole rupiah, then checked against the forward calculation
(each fee line is rounded to the rupiah, half up, and may be capped), so
going forward from the answer always gives at least N, and one rupiah less
would not. An optional rounding step (Rp 100, Rp 500) applies last.

Rates are basis points: 950 = 9.50 %.
"""

from dataclasses import dataclass
from typing import Literal

from app.core.errors import AppError

BP = 10_000
PercentBase = Literal["after_seller_voucher", "price"]
FeeGroup = Literal[
    "promo",
    "shipping",
    "free_shipping",
    "platform",
    "misc",
    "tax",
    "additional_services",
]
FEE_GROUPS: tuple[FeeGroup, ...] = (
    "promo",
    "shipping",
    "free_shipping",
    "platform",
    "misc",
    "tax",
    "additional_services",
)
"""The order the platforms list them in (requirements R23); the seller voucher sits between
promo and shipping, and the adjustment comes after the estimate."""


@dataclass(frozen=True)
class FeeLine:
    group: FeeGroup
    label: str
    fixed: int = 0
    """Rp per unit. May be negative (a rebate, or net shipping in the seller's favour)."""
    percent_bp: int = 0
    cap: int | None = None
    """Upper limit of the percentage part, in Rp. None = no cap."""


@dataclass(frozen=True)
class LineAmount:
    line: FeeLine
    percent_amount: int
    amount: int


@dataclass(frozen=True)
class Breakdown:
    price: int
    seller_voucher: int
    base: int
    """What the percentages were charged on."""
    lines: list[LineAmount]
    fees_total: int
    estimated_payout: int
    """Estimasi Total Penghasilan: price - seller voucher - fees."""
    adjustment: int
    final_payout: int
    """Penghasilan Akhir: estimated payout - adjustment."""


def _half_up(numerator: int, denominator: int) -> int:
    """Round a non-negative fraction to the nearest integer, halves up."""
    return (2 * numerator + denominator) // (2 * denominator)


def _percent_of(base: int, line: FeeLine) -> int:
    amount = _half_up(max(base, 0) * line.percent_bp, BP)
    return min(amount, line.cap) if line.cap is not None else amount


def forward(
    price: int,
    lines: list[FeeLine],
    *,
    seller_voucher: int = 0,
    adjustment: int = 0,
    base_rule: PercentBase = "after_seller_voucher",
) -> Breakdown:
    """What the platform pays out for a given price."""
    base = price - seller_voucher if base_rule == "after_seller_voucher" else price
    amounts: list[LineAmount] = []
    for line in lines:
        pct = _percent_of(base, line)
        amounts.append(LineAmount(line, pct, line.fixed + pct))
    fees = sum(a.amount for a in amounts)
    estimated = price - seller_voucher - fees
    return Breakdown(
        price=price,
        seller_voucher=seller_voucher,
        base=base,
        lines=amounts,
        fees_total=fees,
        estimated_payout=estimated,
        adjustment=adjustment,
        final_payout=estimated - adjustment,
    )


def total_rate_bp(lines: list[FeeLine]) -> int:
    return sum(line.percent_bp for line in lines)


def _ceil_div(a: int, b: int) -> int:
    return -(-a // b)


def _closed_form(
    target: int,
    lines: list[FeeLine],
    capped: set[int],
    seller_voucher: int,
    base_rule: PercentBase,
) -> int:
    fixed = sum(
        line.fixed + ((line.cap or 0) if i in capped else 0) for i, line in enumerate(lines)
    )
    r = sum(line.percent_bp for i, line in enumerate(lines) if i not in capped)
    if base_rule == "after_seller_voucher":
        return seller_voucher + _ceil_div((target + fixed) * BP, BP - r)
    return _ceil_div((target + fixed + seller_voucher) * BP, BP - r)


def backward(
    target_payout: int,
    lines: list[FeeLine],
    *,
    seller_voucher: int = 0,
    adjustment: int = 0,
    base_rule: PercentBase = "after_seller_voucher",
    rounding_step: int = 0,
) -> int:
    """The lowest price whose final payout is at least `target_payout`.

    The adjustment is expected to be taken after the estimate, so it is covered too.
    """
    r = total_rate_bp(lines)
    if r >= BP:
        raise AppError(
            "RATE_TOO_HIGH",
            f"Total potongan persentase {r / 100:.2f}% sudah 100% atau lebih; "
            "tidak ada harga yang bisa menutup biayanya.",
            422,
            {"rate_bp": r},
        )
    need = target_payout + adjustment
    # Capped lines turn into fixed amounts once the price is high enough.
    capped: set[int] = set()
    price = _closed_form(need, lines, capped, seller_voucher, base_rule)
    for _ in range(len(lines)):
        over = {
            i
            for i, line in enumerate(lines)
            if line.cap is not None
            and i not in capped
            and _half_up(
                max(price - seller_voucher if base_rule == "after_seller_voucher" else price, 0)
                * line.percent_bp,
                BP,
            )
            > line.cap
        }
        if not over:
            break
        capped |= over
        price = _closed_form(need, lines, capped, seller_voucher, base_rule)

    def payout(p: int) -> int:
        return forward(
            p, lines, seller_voucher=seller_voucher, adjustment=adjustment, base_rule=base_rule
        ).final_payout

    # Per-line rounding can move the answer by a rupiah or two either way.
    price = max(price, 0)
    for _ in range(10_000):
        if payout(price) >= target_payout:
            break
        price += 1
    for _ in range(10_000):
        if price == 0 or payout(price - 1) < target_payout:
            break
        price -= 1
    if rounding_step > 0:
        price = _ceil_div(price, rounding_step) * rounding_step
    return price
