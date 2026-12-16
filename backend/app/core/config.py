from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import EmailStr, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Placeholder only; Settings rejects it in production.
_DEV_SECRET = "dev-only-change-me-never-use-in-production"  # noqa: S105
_PLAIN_PG_SCHEMES = {"postgres", "postgresql"}


_PASTED_KEYS = (
    "kiriminaja_api_key",
    "midtrans_server_key",
    "midtrans_client_key",
    "marketplace_token_key",
    "shopee_partner_id",
    "shopee_partner_key",
    "tiktok_shop_app_key",
    "tiktok_shop_app_secret",
    "lazada_app_key",
    "lazada_app_secret",
    "blibli_client_id",
    "blibli_client_key",
    "vapid_public_key",
    "vapid_private_key",
    "vapid_subject",
)
"""Third-party keys someone pastes by hand; surrounding whitespace is never part of them."""


class Settings(BaseSettings):
    """All runtime configuration. Every field is an env var (see .env.example)."""

    # hide_input_in_errors: a refused setting must not print the other values (keys) to logs.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    app_env: Literal["development", "test", "production"] = "development"
    app_name: str = "Petshop API"
    app_url: str = "http://localhost:3000"
    """Public storefront URL, used in emails."""

    database_url: str = "postgresql+asyncpg://petshop:petshop@localhost:5432/petshop"
    db_echo: bool = False
    timescale_enabled: bool = True
    """False on hosts whose Postgres lacks Timescale's Community features, such as Render (D34)."""

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
    """Exact browser origins allowed to call the API (CORS + Origin check, D30). No wildcards."""

    # First user (D22). Required in production.
    superadmin_email: EmailStr | None = None

    # Auth (D17, D21)
    jwt_secret: str = _DEV_SECRET
    auth_code_secret: str = _DEV_SECRET
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    login_code_minutes: int = 10
    login_code_max_attempts: int = 5
    login_code_resend_seconds: int = 60
    login_code_per_email_per_hour: int = 5
    login_code_per_ip_per_hour: int = 20

    # Email (SMTP works with Mailpit in dev and Brevo/any provider in prod, D11)
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_starttls: bool = False
    mail_from: str = "Petshop <no-reply@localhost>"

    # Images (D18, D43): S3-compatible bucket (SeaweedFS in dev), or `local`: files
    # under MEDIA_DIR, served by the backend at /media. In production `local` needs
    # a persistent disk mounted at MEDIA_DIR (Render Disk) and MEDIA_PUBLIC_URL.
    storage_backend: Literal["s3", "local"] = "s3"
    media_dir: str = "var/media"
    # Public base URL of /media, e.g. https://<backend>.onrender.com/media.
    # Empty = S3_PUBLIC_URL (the dev setup in .env.example).
    media_public_url: str | None = None
    s3_endpoint: str | None = "http://localhost:8333"
    s3_bucket: str = "petshop"
    s3_access_key: str = "petshop"
    s3_secret_key: str = "petshop-dev-secret"  # noqa: S105 (dev default, like compose)
    s3_region: str = "auto"
    s3_public_url: str = "http://localhost:8333/petshop"
    """Base URL the browser loads images from (CDN or bucket URL), no trailing slash."""
    upload_max_bytes: int = 10 * 1024 * 1024

    # Orders (D6). Order numbers are <prefix>-YYMMDD-XXXX. KiriminAja needs the same
    # prefix registered on the account, at least 3 letters (D10). 6 letters max keeps
    # the number within 20 chars (orders.number and KiriminAja's order_id limit).
    order_number_prefix: str = Field(default="PSH", pattern=r"^[A-Z]{3,6}$")

    # Shipping (D10). The same key signs KiriminAja's webhooks to us.
    kiriminaja_api_key: str | None = None
    kiriminaja_sandbox: bool | None = None
    """None = sandbox unless APP_ENV=production. The Render demo runs production mode on sandbox."""
    shipping_provider: Literal["kiriminaja", "fake"] = "kiriminaja"
    """`fake` serves a few made-up areas and rates for local runs; production refuses it."""
    shipping_rate_cache_hours: int = 6
    """R16: rate lookups are cached per origin, destination and weight bucket."""
    shipping_weight_bucket_grams: int = Field(default=100, ge=1)
    """Cart weight is rounded up to this step for quoting and caching."""
    shipping_tier_groups: dict[str, str] = Field(
        default_factory=lambda: {
            "same_day": "sameday",
            "one_day": "nextday",
            "next_day": "nextday",
            "regular": "regular",
            "economy": "regular",
            "cargo": "cargo",
        }
    )
    """KiriminAja service `group` → our tier (R16). Unknown groups are hidden."""
    shipping_tier_overrides: dict[str, str] = Field(default_factory=lambda: {})
    """`courier:SERVICE` (e.g. `jne:JTR23`) → tier, or `hidden`. Wins over the group."""

    # Payments (R15, D8). Midtrans Snap.
    midtrans_server_key: str | None = None
    midtrans_client_key: str | None = None
    midtrans_sandbox: bool | None = None
    """None = sandbox unless APP_ENV=production."""
    payment_gateway: Literal["midtrans", "fake"] = "midtrans"
    """`fake` lets a local run pay with a button instead of Snap; production refuses it."""
    payment_window_hours: int = 24
    """R15: VA (and the Snap token) stay open this long."""
    payment_window_instant_minutes: int = 15
    """R15: QRIS and e-wallets."""

    # Marketplaces (R24, D40). Real connectors don't exist yet (open question 11).
    marketplace_channels: Literal["none", "fake", "live"] = "none"
    """`live` = the real connectors, each one available once its app keys below are set.
    `fake` serves in-memory platforms for local runs; production refuses it."""
    marketplace_token_key: str | None = None
    """Fernet key that encrypts platform tokens and seller keys at rest. Required for `live`.
    Make one with `Fernet.generate_key()` (docs/marketplace-connectors.md)."""
    marketplace_sandbox: bool | None = None
    """None = the platforms' test hosts unless APP_ENV=production (only Shopee and Blibli
    have separate ones)."""
    # One app per platform, registered in the client's name (N8). docs/marketplace-connectors.md
    shopee_partner_id: str | None = None
    shopee_partner_key: str | None = None
    tiktok_shop_app_key: str | None = None
    """TikTok Shop Partner Center app. Tokopedia shops use the same API and app (D44)."""
    tiktok_shop_app_secret: str | None = None
    tiktok_shop_auth_url: str = "https://auth.tiktok-shops.com/oauth/authorize"
    tiktok_shop_shop_code: str | None = None
    """Which authorised shop is the TikTok one, when the seller account has several."""
    tokopedia_shop_code: str | None = None
    """Which authorised shop is the Tokopedia one, when the seller account has several."""
    lazada_app_key: str | None = None
    lazada_app_secret: str | None = None
    blibli_client_id: str | None = None
    """Blibli API client (Basic auth). Each seller's own API key is entered when connecting."""
    blibli_client_key: str | None = None
    blibli_channel_id: str = "petshop"

    # Push notifications (R27, D46). Empty keys = push is off: no opt-in UI, nothing sent.
    # Make the pair once with `npx web-push generate-vapid-keys` (README).
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    """Secret. Changing the pair invalidates every subscription."""
    vapid_subject: str = ""
    """`mailto:` the store's address (or an https URL): push services contact it on abuse."""
    push_delivery: Literal["background", "worker"] = "background"
    """Who sends after the commit: a background task in the API process (Render, no worker)
    or the worker polling the outbox (compose)."""
    push_broadcasts_enabled: bool = True
    """A24 promo broadcasts. Open question 17: false hides A24 and the "Promo" switch."""
    push_unprocessed_hours: int = Field(default=4, ge=1, le=72)
    """Staff alert for a paid order still `paid` after this many hours (R27)."""

    # Jobs (D9). Lets an outside scheduler run the expiry backstop where there's no worker.
    jobs_secret: str | None = None

    # Proxies (D30, D39). Where the browser's IP and scheme come from. `peer` trusts
    # nothing; `x-forwarded-for` takes the entry TRUSTED_PROXY_HOPS from the right
    # (Caddy: 1); `true-client-ip` reads Cloudflare's header (Render). Never the leftmost
    # X-Forwarded-For entry, which the client can write.
    client_ip_source: Literal["peer", "x-forwarded-for", "true-client-ip"] = "peer"
    trusted_proxy_hops: int = Field(default=1, ge=1, le=5)
    proxy_secret: str | None = None
    """Shared with the frontend's /api proxy (D34): with it, X-Petshop-Client-IP is trusted."""

    # Abuse limits (D39)
    max_body_bytes: int = Field(default=1024 * 1024, ge=1024)
    """Largest JSON/form body. Multipart uploads to /api/v1/admin get UPLOAD_MAX_BYTES + 64 KiB."""
    rate_limit_enabled: bool = True

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def push_enabled(self) -> bool:
        return bool(self.vapid_public_key and self.vapid_private_key and self.vapid_subject)

    @property
    def kiriminaja_is_sandbox(self) -> bool:
        return (
            not self.is_production if self.kiriminaja_sandbox is None else self.kiriminaja_sandbox
        )

    @property
    def marketplace_is_sandbox(self) -> bool:
        return (
            not self.is_production if self.marketplace_sandbox is None else self.marketplace_sandbox
        )

    @property
    def midtrans_is_sandbox(self) -> bool:
        return not self.is_production if self.midtrans_sandbox is None else self.midtrans_sandbox

    @field_validator(*_PASTED_KEYS, mode="before")
    @classmethod
    def _strip_pasted_key(cls, value: object) -> object:
        """Keys pasted into a dashboard often carry a trailing space or newline. Midtrans
        ignores it on API calls but not in our webhook signature check, so every
        notification failed as "tanda tangan salah" while payments still settled."""
        return value.strip() if isinstance(value, str) else value

    @field_validator("database_url")
    @classmethod
    def _use_asyncpg(cls, url: str) -> str:
        """Hosts hand out postgres:// or postgresql:// URLs; our engine needs the asyncpg driver."""
        scheme, separator, rest = url.partition("://")
        return f"postgresql+asyncpg://{rest}" if scheme in _PLAIN_PG_SCHEMES and separator else url

    @model_validator(mode="after")
    def _origins_are_exact(self) -> Settings:
        """Every environment: CORS origins must be plain scheme://host[:port] values (D30)."""
        self.cors_origins = [normalize_origin(o) for o in self.cors_origins]
        bad = [o for o in self.cors_origins if not _is_exact_origin(o)]
        if bad:
            raise ValueError(
                "CORS_ORIGINS must be exact origins like https://shop.example (no '*', "
                "no path, no trailing slash): " + ", ".join(bad)
            )
        return self

    @model_validator(mode="after")
    def _push_keys_together(self) -> Settings:
        """All three VAPID values or none (D46); a half-set pair would fail every send."""
        values = (self.vapid_public_key, self.vapid_private_key, self.vapid_subject)
        if any(values) and not all(values):
            raise ValueError("VAPID_PUBLIC_KEY, VAPID_PRIVATE_KEY and VAPID_SUBJECT go together")
        if self.vapid_subject and not self.vapid_subject.startswith(("mailto:", "https://")):
            raise ValueError("VAPID_SUBJECT must be mailto:<address> or an https:// URL")
        return self

    @model_validator(mode="after")
    def _production_requirements(self) -> Settings:
        if not self.is_production:
            return self
        missing = [
            name
            for name, bad in (
                ("SUPERADMIN_EMAIL", self.superadmin_email is None),
                ("JWT_SECRET", self.jwt_secret == _DEV_SECRET or len(self.jwt_secret) < 32),
                (
                    "AUTH_CODE_SECRET",
                    self.auth_code_secret == _DEV_SECRET or len(self.auth_code_secret) < 32,
                ),
                # The frontend proxy and SSR identify themselves with it (D39).
                ("PROXY_SECRET", len(self.proxy_secret or "") < 32),
                # Optional, but a short one is guessable (D30).
                ("JOBS_SECRET", 0 < len(self.jobs_secret or "") < 32),
            )
            if bad
        ]
        problems: list[str] = []
        if missing:
            problems.append(
                "production needs these set (secrets: 32+ random chars): " + ", ".join(missing)
            )
        problems += _production_url_problems(self.app_url, self.cors_origins)
        if self.storage_backend == "local":
            problems += _production_media_problems(self.media_dir, self.media_public_url)
        if self.shipping_provider != "kiriminaja" or self.payment_gateway != "midtrans":
            problems.append("SHIPPING_PROVIDER and PAYMENT_GATEWAY can't be fake in production")
        if self.marketplace_channels == "fake":
            problems.append("MARKETPLACE_CHANNELS can't be fake in production")
        if self.marketplace_channels == "live" and len(self.marketplace_token_key or "") != 44:
            problems.append("MARKETPLACE_CHANNELS=live needs MARKETPLACE_TOKEN_KEY (a Fernet key)")
        if not self.rate_limit_enabled:
            problems.append("RATE_LIMIT_ENABLED can't be false in production (D39)")
        if problems:
            raise ValueError("; ".join(problems))
        return self


_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "0.0.0.0"}  # noqa: S104 (a name to reject, not a bind)


def normalize_origin(origin: str) -> str:
    """Browsers send origins lowercased and without a trailing slash."""
    return origin.strip().rstrip("/").lower()


def _is_exact_origin(origin: str) -> bool:
    if "*" in origin:
        return False
    parts = urlsplit(origin)
    return (
        parts.scheme in {"http", "https"}
        and bool(parts.hostname)
        and parts.path == ""
        and not parts.query
        and not parts.fragment
        and parts.username is None
    )


def _is_local(host: str | None) -> bool:
    return host is None or host in _LOCAL_HOSTS or host.endswith(".localhost")


def _production_url_problems(app_url: str, origins: list[str]) -> list[str]:
    problems: list[str] = []
    app = urlsplit(app_url)
    if app.scheme != "https" or _is_local(app.hostname):
        problems.append(f"APP_URL must be a public https:// URL, got {app_url!r}")
    if not origins:
        problems.append("CORS_ORIGINS is empty")
    for origin in origins:
        parts = urlsplit(origin)
        if parts.scheme != "https":
            problems.append(f"CORS origin must be https://, got {origin!r}")
        elif _is_local(parts.hostname):
            problems.append(f"CORS origin must not be local, got {origin!r}")
    return problems


def _production_media_problems(media_dir: str, public_url: str | None) -> list[str]:
    """STORAGE_BACKEND=local in production: files must land on the mounted disk (D43)."""
    problems: list[str] = []
    if not media_dir.startswith("/"):
        problems.append(
            f"MEDIA_DIR must be the absolute mount path of a persistent disk, got {media_dir!r}"
        )
    parts = urlsplit(public_url or "")
    if parts.scheme != "https" or _is_local(parts.hostname):
        problems.append(
            f"MEDIA_PUBLIC_URL must be a public https:// URL ending in /media, got {public_url!r}"
        )
    return problems


@lru_cache
def get_settings() -> Settings:
    return Settings()
