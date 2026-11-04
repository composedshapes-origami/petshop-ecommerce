"""Import every table model here so Alembic's autogenerate sees it."""

from app.models.activity import AdminActivity
from app.models.auth import LoginCode, RefreshToken, Role, User, UserRole
from app.models.base import IdMixin, TimestampMixin
from app.models.brand import BrandVersion
from app.models.catalog import Category, Product, ProductVariant, StockMovement
from app.models.orders import (
    Address,
    Order,
    OrderItem,
    OrderStatusHistory,
    Payment,
    PaymentNotification,
    SalesEvent,
)
from app.models.rbac import MenuNode, Permission, RolePermission
from app.models.vouchers import Voucher, VoucherCategory, VoucherProduct, VoucherRedemption

__all__ = [
    "Address",
    "AdminActivity",
    "BrandVersion",
    "Category",
    "IdMixin",
    "LoginCode",
    "MenuNode",
    "Order",
    "OrderItem",
    "OrderStatusHistory",
    "Payment",
    "PaymentNotification",
    "Permission",
    "Product",
    "ProductVariant",
    "RefreshToken",
    "Role",
    "RolePermission",
    "SalesEvent",
    "StockMovement",
    "TimestampMixin",
    "User",
    "UserRole",
    "Voucher",
    "VoucherCategory",
    "VoucherProduct",
    "VoucherRedemption",
]
