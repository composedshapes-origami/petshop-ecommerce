"""WCAG 2.2 contrast ratios for brand colours (N3, D31).

Mirrors frontend/app/lib/contrast.ts, which gives live feedback in the admin.
This one is the authority: publishing is refused if any pair fails.
"""

from app.schemas.brand import BrandColors, ContrastCheck

WHITE = "#ffffff"
AA_TEXT = 4.5

# (key, foreground, background): every text-on-colour pair the storefront uses.
PAIRS: tuple[tuple[str, str, str], ...] = (
    ("ink_on_white", "ink", "white"),
    ("muted_on_white", "muted", "white"),
    ("white_on_navy_900", "white", "navy_900"),
    ("navy_950_on_sun_400", "navy_950", "sun_400"),
    ("ink_on_card", "ink", "card"),
)


def _channel(c: int) -> float:
    s = c / 255
    return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4


def luminance(hex_color: str) -> float:
    r, g, b = (int(hex_color[i : i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast_ratio(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def check_contrast(colors: BrandColors) -> list[ContrastCheck]:
    values = {**colors.model_dump(), "white": WHITE}
    checks: list[ContrastCheck] = []
    for key, fg, bg in PAIRS:
        ratio = round(contrast_ratio(values[fg], values[bg]), 2)
        checks.append(
            ContrastCheck(
                key=key,
                foreground=fg,
                background=bg,
                ratio=ratio,
                minimum=AA_TEXT,
                passes=ratio >= AA_TEXT,
            )
        )
    return checks
