"""Import every table model here so Alembic's autogenerate sees it."""

from app.models.activity import AdminActivity
from app.models.auth import LoginCode, RefreshToken, Role, User, UserRole
from app.models.base import IdMixin, TimestampMixin
from app.models.brand import BrandVersion
from app.models.cart import Cart, CartItem, RateEvent
from app.models.catalog import Category, Product, ProductVariant, StockMovement
from app.models.contact import ContactMessage
from app.models.content import (
    Banner,
    BlogPost,
    Faq,
    Media,
    Page,
    ProductImage,
    StoreSettings,
)
from app.models.email_change import EmailChange
from app.models.marketplace import (
    MarketplaceConnection,
    MarketplaceFeeLine,
    MarketplaceFeeSet,
    MarketplaceListing,
    MarketplaceOrder,
    MarketplaceOrderItem,
    MarketplaceSettings,
)
from app.models.orders import (
    Address,
    Order,
    OrderItem,
    OrderStatusHistory,
    Payment,
    PaymentNotification,
    SalesEvent,
)
from app.models.push import PushAlertMark, PushBroadcast, PushOutbox, PushSubscription
from app.models.rbac import MenuNode, Permission, RolePermission
from app.models.retention import DataRetention
from app.models.search import SearchEvent
from app.models.shipping import ShippingCache, ShippingNotification
from app.models.vouchers import Voucher, VoucherCategory, VoucherProduct, VoucherRedemption
from app.models.wishlist import WishlistItem

__all__ = [
    "Address",
    "AdminActivity",
    "Banner",
    "BlogPost",
    "BrandVersion",
    "Cart",
    "CartItem",
    "Category",
    "ContactMessage",
    "DataRetention",
    "EmailChange",
    "Faq",
    "IdMixin",
    "LoginCode",
    "MarketplaceConnection",
    "MarketplaceFeeLine",
    "MarketplaceFeeSet",
    "MarketplaceListing",
    "MarketplaceOrder",
    "MarketplaceOrderItem",
    "MarketplaceSettings",
    "Media",
    "MenuNode",
    "Order",
    "OrderItem",
    "OrderStatusHistory",
    "Page",
    "Payment",
    "PaymentNotification",
    "Permission",
    "Product",
    "ProductImage",
    "ProductVariant",
    "PushAlertMark",
    "PushBroadcast",
    "PushOutbox",
    "PushSubscription",
    "RateEvent",
    "RefreshToken",
    "Role",
    "RolePermission",
    "SalesEvent",
    "SearchEvent",
    "ShippingCache",
    "ShippingNotification",
    "StockMovement",
    "StoreSettings",
    "TimestampMixin",
    "User",
    "UserRole",
    "Voucher",
    "VoucherCategory",
    "VoucherProduct",
    "VoucherRedemption",
    "WishlistItem",
]
