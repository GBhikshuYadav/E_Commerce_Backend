import pytest
import uuid
from app.core.database import Base
from app.models import (
    Role,
    Profile,
    UserRole,
    CustomerAddress,
    AuthAuditLog,
    Vendor,
    VendorStatusEnum,
    VendorMembership,
    VendorDocument,
    VendorSettlement,
    Category,
    Brand,
    Product,
    ProductStatusEnum,
    ProductVariant,
    ProductImage,
    Inventory,
    InventoryReservation,
    Cart,
    CartItem,
    Wishlist,
    WishlistItem,
    Order,
    OrderStatusEnum,
    VendorOrder,
    VendorFulfillmentEnum,
    OrderItem,
    Shipment,
    ShipmentTrackingEvent,
    Return,
    ReturnStatusEnum,
    ReturnItem,
    Refund,
    RefundStatusEnum,
    Payment,
    PaymentStatusEnum,
    Coupon,
    ProductReview,
    Banner,
)

def test_models_metadata_count():
    """Verify that all 32 required tables are present in SQLAlchemy Base.metadata."""
    tables = Base.metadata.tables
    assert len(tables) == 32
    expected_tables = {
        "roles", "profiles", "user_roles", "customer_addresses", "auth_audit_logs",
        "vendors", "vendor_memberships", "vendor_documents", "vendor_settlements",
        "categories", "brands", "products", "product_variants", "product_images",
        "inventory", "inventory_reservations", "carts", "cart_items", "wishlists",
        "wishlist_items", "orders", "vendor_orders", "order_items", "shipments",
        "shipment_tracking_events", "returns", "return_items", "refunds",
        "payments", "coupons", "product_reviews", "banners"
    }
    assert expected_tables == set(tables.keys())

def test_role_model_instantiation():
    role = Role(name="customer")
    assert role.name == "customer"

def test_category_model_instantiation():
    cat = Category(name="Electronics", slug="electronics", display_order=2, is_active=True)
    assert cat.name == "Electronics"
    assert cat.slug == "electronics"

def test_product_model_instantiation():
    p_id = uuid.uuid4()
    v_id = uuid.uuid4()
    prod = Product(
        id=p_id,
        vendor_id=v_id,
        category_id=1,
        title="Flagship Smartphone 5G",
        slug="flagship-smartphone-5g",
        status=ProductStatusEnum.PUBLISHED,
        is_returnable=True
    )
    assert prod.title == "Flagship Smartphone 5G"
    assert prod.status == ProductStatusEnum.PUBLISHED

def test_cart_and_item_instantiation():
    c_id = uuid.uuid4()
    cart = Cart(id=c_id, guest_token="guest_token_123")
    variant_id = uuid.uuid4()
    item = CartItem(cart_id=c_id, variant_id=variant_id, quantity=2)
    assert cart.guest_token == "guest_token_123"
    assert item.quantity == 2

def test_order_and_vendor_order_instantiation():
    o_id = uuid.uuid4()
    order = Order(
        id=o_id,
        order_number="ORD-20261101-1001",
        customer_id=uuid.uuid4(),
        subtotal=2499.0,
        total_amount=2499.0,
        order_status=OrderStatusEnum.CONFIRMED,
        shipping_address_snapshot={"city": "Bengaluru", "pincode": "560001"}
    )
    assert order.order_number == "ORD-20261101-1001"
    assert order.order_status == OrderStatusEnum.CONFIRMED

def test_inventory_model():
    inv = Inventory(
        variant_id=uuid.uuid4(),
        available_quantity=50,
        reserved_quantity=5,
        low_stock_threshold=5
    )
    assert inv.available_quantity == 50
    assert inv.reserved_quantity == 5

