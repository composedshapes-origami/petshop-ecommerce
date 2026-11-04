"""Import every table model here so Alembic's autogenerate sees it."""

from app.models.activity import AdminActivity
from app.models.auth import LoginCode, RefreshToken, Role, User, UserRole
from app.models.base import IdMixin, TimestampMixin
from app.models.brand import BrandVersion
from app.models.catalog import Category, Product, ProductVariant, StockMovement
from app.models.rbac import MenuNode, Permission, RolePermission
from app.models.vouchers import Voucher, VoucherCategory, VoucherProduct, VoucherRedemption

__all__ = [
    "AdminActivity",
    "BrandVersion",
    "Category",
    "IdMixin",
    "LoginCode",
    "MenuNode",
    "Permission",
    "Product",
    "ProductVariant",
    "RefreshToken",
    "Role",
    "RolePermission",
    "StockMovement",
    "TimestampMixin",
    "User",
    "UserRole",
    "Voucher",
    "VoucherCategory",
    "VoucherProduct",
    "VoucherRedemption",
]
