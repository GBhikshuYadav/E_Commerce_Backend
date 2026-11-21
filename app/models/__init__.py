"""SQLAlchemy ORM models package for ShopSphere."""
from app.core.database import Base

from app.models.user import (
    Role,
    Profile,
    UserRole,
    CustomerAddress,
    AuthAuditLog,
)
from app.models.vendor import (
    VendorStatusEnum,
    Vendor,
    VendorMembership,
    VendorDocument,
    VendorSettlement,
)
from app.models.catalog import (
    ProductStatusEnum,
    Category,
    Brand,
    Product,
    ProductVariant,
    ProductImage,
    Inventory,
    InventoryReservation,
)
from app.models.cart import (
    Cart,
    CartItem,
    Wishlist,
    WishlistItem,
)
from app.models.order import (
    OrderStatusEnum,
    VendorFulfillmentEnum,
    ReturnStatusEnum,
    RefundStatusEnum,
    Order,
    VendorOrder,
    OrderItem,
    Shipment,
    ShipmentTrackingEvent,
    Return,
    ReturnItem,
    Refund,
)
from app.models.payment import (
    PaymentStatusEnum,
    Payment,
    Coupon,
)
from app.models.engagement import (
    ProductReview,
    Banner,
)

__all__ = [
    "Base",
    # User
    "Role",
    "Profile",
    "UserRole",
    "CustomerAddress",
    "AuthAuditLog",
    # Vendor
    "VendorStatusEnum",
    "Vendor",
    "VendorMembership",
    "VendorDocument",
    "VendorSettlement",
    # Catalog
    "ProductStatusEnum",
    "Category",
    "Brand",
    "Product",
    "ProductVariant",
    "ProductImage",
    "Inventory",
    "InventoryReservation",
    # Cart
    "Cart",
    "CartItem",
    "Wishlist",
    "WishlistItem",
    # Order
    "OrderStatusEnum",
    "VendorFulfillmentEnum",
    "ReturnStatusEnum",
    "RefundStatusEnum",
    "Order",
    "VendorOrder",
    "OrderItem",
    "Shipment",
    "ShipmentTrackingEvent",
    "Return",
    "ReturnItem",
    "Refund",
    # Payment
    "PaymentStatusEnum",
    "Payment",
    "Coupon",
    # Engagement
    "ProductReview",
    "Banner",
]
