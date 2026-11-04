"""Import every table model here so Alembic's autogenerate sees it."""

from app.models.activity import AdminActivity
from app.models.auth import LoginCode, RefreshToken, Role, User, UserRole
from app.models.base import IdMixin, TimestampMixin
from app.models.brand import BrandVersion
from app.models.rbac import MenuNode, Permission, RolePermission

__all__ = [
    "AdminActivity",
    "BrandVersion",
    "IdMixin",
    "LoginCode",
    "MenuNode",
    "Permission",
    "RefreshToken",
    "Role",
    "RolePermission",
    "TimestampMixin",
    "User",
    "UserRole",
]
