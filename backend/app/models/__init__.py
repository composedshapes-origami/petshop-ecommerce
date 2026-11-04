"""Import every table model here so Alembic's autogenerate sees it."""

from app.models.auth import LoginCode, RefreshToken, Role, User, UserRole
from app.models.base import IdMixin, TimestampMixin
from app.models.brand import BrandVersion

__all__ = [
    "BrandVersion",
    "IdMixin",
    "LoginCode",
    "RefreshToken",
    "Role",
    "TimestampMixin",
    "User",
    "UserRole",
]
