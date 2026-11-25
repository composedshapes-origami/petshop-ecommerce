"""Secrets at rest (D44): marketplace tokens and seller keys, encrypted with Fernet.

The key is MARKETPLACE_TOKEN_KEY. Production with live connectors refuses to start without
it (config.py). Local runs and tests without one derive a key from JWT_SECRET, which is
fine for fake tokens and never for real ones.
"""

import base64
import hashlib
import json

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings
from app.core.errors import AppError


def _fernet() -> Fernet:
    settings = get_settings()
    key = settings.marketplace_token_key
    if not key:
        digest = hashlib.sha256(settings.jwt_secret.encode()).digest()
        key = base64.urlsafe_b64encode(digest).decode()
    return Fernet(key.encode())


def seal(data: dict[str, str]) -> str:
    return _fernet().encrypt(json.dumps(data).encode()).decode()


def unseal(token: str) -> dict[str, str]:
    try:
        value = json.loads(_fernet().decrypt(token.encode()))
    except (InvalidToken, ValueError) as exc:
        raise AppError(
            "MARKETPLACE_SECRETS_UNREADABLE",
            "Kunci platform tersimpan tidak bisa dibaca (MARKETPLACE_TOKEN_KEY berubah?). "
            "Hubungkan ulang platformnya.",
            500,
        ) from exc
    return {str(k): str(v) for k, v in value.items()}
