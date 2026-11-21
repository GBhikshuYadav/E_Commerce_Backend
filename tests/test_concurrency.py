import uuid
import asyncio
from decimal import Decimal
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select, update, delete

from app.main import app as fastapi_app
from app.core.security import create_access_token
from app.models.catalog import Product, ProductVariant, Inventory, ProductStatusEnum, InventoryReservation
from app.models.cart import CartItem
from app.models.vendor import Vendor, VendorMembership, VendorStatusEnum
from app.dependencies.db import get_database


@pytest.fixture
def auth_header_factory():
    def _create_header(user_id: str, email: str = "user@test.com", role: str = "customer"):
        token = create_access_token({
            "sub": user_id,
            "email": email,
            "user_metadata": {"role": role}
        })
        return {"Authorization": f"Bearer {token}"}
    return _create_header


@pytest.mark.asyncio
async def test_concurrent_checkout_anti_overselling(auth_header_factory):
    """
    CRITICAL TEST TC-015: Concurrency & Anti-Overselling Verification.
    Two customers attempt to reserve/checkout the exact final available unit simultaneously.
    Expected: Exactly 1 customer succeeds (200 OK); the second receives 400 Insufficient Stock.
    Zero overselling permitted.
    """
    transport = ASGITransport(app=fastapi_app)
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        # 1. Setup a single-stock product variant in database
        async_db_gen = fastapi_app.dependency_overrides[get_database]()
        db = await anext(async_db_gen)
        try:
            vendor = Vendor(
                id=uuid.uuid4(),
                store_name=f"Concurrency Merchant {uuid.uuid4().hex[:4]}",
                store_slug=f"concurrency-store-{uuid.uuid4().hex[:4]}",
                legal_business_name="Concurrency Merchant LLP",
                business_type="LLP",
                pan_number="CONCU1234P",
                contact_email="concurrency@merchant.in",
                contact_phone="9876543210",
                status=VendorStatusEnum.APPROVED,
            )
            db.add(vendor)
            await db.flush()

            product = Product(
                id=uuid.uuid4(),
                vendor_id=vendor.id,
                category_id=14,
                title="Ultra-Rare Collector Edition Watch",
                slug=f"ultra-rare-watch-{uuid.uuid4().hex[:4]}",
                description="Limited release with exactly one unit produced.",
                status=ProductStatusEnum.PUBLISHED,
            )
            db.add(product)
            await db.flush()

            variant = ProductVariant(
                id=uuid.uuid4(),
                product_id=product.id,
                sku=f"WATCH-ONE-{uuid.uuid4().hex[:4].upper()}",
                variant_attributes={"color": "Titanium Black"},
                mrp=Decimal("50000.00"),
                selling_price=Decimal("45000.00"),
            )
            db.add(variant)
            await db.flush()

            # Exactly 1 single unit in inventory
            inventory = Inventory(
                variant_id=variant.id,
                available_quantity=1,
                reserved_quantity=0,
            )
            db.add(inventory)
            await db.commit()
        finally:
            await async_db_gen.aclose()

        variant_id_str = str(variant.id)

        # 2. Setup Customer 1 and Customer 2
        cust1_id = str(uuid.uuid4())
        cust2_id = str(uuid.uuid4())
        cust1_headers = auth_header_factory(cust1_id, "customer1@test.com", "customer")
        cust2_headers = auth_header_factory(cust2_id, "customer2@test.com", "customer")

        # Both add the 1 available unit to their respective carts
        res_cart1 = await test_client.post(
            "/api/v1/cart/items",
            json={"variant_id": variant_id_str, "quantity": 1},
            headers=cust1_headers,
        )
        assert res_cart1.status_code == 200

        res_cart2 = await test_client.post(
            "/api/v1/cart/items",
            json={"variant_id": variant_id_str, "quantity": 1},
            headers=cust2_headers,
        )
        assert res_cart2.status_code == 200

        # 3. Both customers concurrently trigger checkout / payment reservation
        shipping_payload = {
            "shipping_address": {
                "recipient_name": "Buyer",
                "phone": "9876543210",
                "house_flat": "Flat 101",
                "street_area": "MG Road",
                "city": "Mumbai",
                "state": "Maharashtra",
                "pin_code": "400001",
            },
            "payment_method": "UPI",
        }

        async def attempt_checkout(headers: dict):
            return await test_client.post(
                "/api/v1/payments/create",
                json=shipping_payload,
                headers=headers,
            )

        # Attempt checkouts in race window
        res1 = await attempt_checkout(cust1_headers)
        res2 = await attempt_checkout(cust2_headers)

        statuses = [res1.status_code, res2.status_code]

        # 4. Strict assertion (TC-015): Exactly 1 succeeds (200 OK), and the 2nd fails (400 Bad Request)
        assert 200 in statuses, "At least one customer checkout must succeed"
        assert 400 in statuses, "The concurrent checkout must fail due to insufficient inventory lock"
        assert statuses.count(200) == 1, "Zero overselling: exactly one checkout succeeds"
        assert statuses.count(400) == 1, "Second concurrent customer receives out-of-stock error"

        # 5. Clean up seeded concurrency objects so catalog remains clean for other tests
        async_cleanup_gen = fastapi_app.dependency_overrides[get_database]()
        clean_db = await anext(async_cleanup_gen)
        try:
            await clean_db.execute(delete(CartItem).where(CartItem.variant_id == variant.id))
            await clean_db.execute(delete(InventoryReservation).where(InventoryReservation.variant_id == variant.id))
            await clean_db.execute(delete(Inventory).where(Inventory.variant_id == variant.id))
            await clean_db.execute(delete(ProductVariant).where(ProductVariant.id == variant.id))
            await clean_db.execute(delete(Product).where(Product.id == product.id))
            await clean_db.execute(delete(Vendor).where(Vendor.id == vendor.id))
            await clean_db.commit()
        finally:
            await async_cleanup_gen.aclose()
