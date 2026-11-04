"""Import every table model here so Alembic's autogenerate sees it."""

from app.models.auth import LoginCode, RefreshToken, Role, User, UserRole
from app.models.base import IdMixin, TimestampMixin

__all__ = ["IdMixin", "LoginCode", "RefreshToken", "Role", "TimestampMixin", "User", "UserRole"]
