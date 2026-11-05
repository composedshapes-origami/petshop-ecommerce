"""Login codes and tokens (D17, D21). No passwords anywhere."""

import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt

from app.core.config import get_settings

CODE_DIGITS = 6
_ALGORITHM = "HS256"


def normalize_email(email: str) -> str:
    """Every lookup, insert and comparison uses this form."""
    return email.strip().lower()


def new_login_code() -> str:
    return f"{secrets.randbelow(10**CODE_DIGITS):0{CODE_DIGITS}d}"


def hash_login_code(email: str, code: str) -> str:
    """HMAC-SHA256 keyed with AUTH_CODE_SECRET. Bound to the email, so a hash leak
    can't be replayed for another address and can't be brute-forced offline."""
    key = get_settings().auth_code_secret.encode()
    msg = f"{normalize_email(email)}:{code}".encode()
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def login_code_matches(email: str, code: str, stored_hash: str) -> bool:
    return hmac.compare_digest(hash_login_code(email, code), stored_hash)


def create_access_token(
    user_id: uuid.UUID, now: datetime | None = None, scope: str = "shop"
) -> str:
    settings = get_settings()
    issued = now or datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "typ": "access",
        "scp": scope,
        "iat": issued,
        "exp": issued + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=_ALGORITHM)


def decode_access_token(token: str) -> uuid.UUID | None:
    """User id from a valid, unexpired access token; None otherwise."""
    try:
        payload = jwt.decode(token, get_settings().jwt_secret, algorithms=[_ALGORITHM])
    except jwt.PyJWTError:
        return None
    if payload.get("typ") != "access":
        return None
    try:
        return uuid.UUID(str(payload["sub"]))
    except KeyError, ValueError:
        return None


def access_token_scope(token: str) -> str | None:
    """The session scope of a valid token (D25). Tokens without one count as `shop`."""
    try:
        payload = jwt.decode(token, get_settings().jwt_secret, algorithms=[_ALGORITHM])
    except jwt.PyJWTError:
        return None
    return "admin" if payload.get("scp") == "admin" else "shop"


def new_refresh_token() -> tuple[str, str]:
    """(raw token for the cookie, SHA-256 hash for the database)."""
    raw = secrets.token_urlsafe(32)
    return raw, hash_refresh_token(raw)


def hash_refresh_token(raw: str) -> str:
    # Plain SHA-256 is enough: the token is 256 random bits, not a guessable secret.
    return hashlib.sha256(raw.encode()).hexdigest()
