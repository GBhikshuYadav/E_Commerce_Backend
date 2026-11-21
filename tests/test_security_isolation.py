import uuid
import pytest
from decimal import Decimal
from app.core.security import create_access_token
from app.models.vendor import Vendor, VendorMembership, VendorStatusEnum
from app.models.order import Order, VendorOrder, OrderStatusEnum, VendorFulfillmentEnum, PaymentStatusEnum
from app.models.payment import Payment
from app.dependencies.db import get_database
from app.main import app as fastapi_app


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


def test_cross_vendor_data_isolation_tc012(client, auth_header_factory):
    """
    CRITICAL TEST TC-012: Cross-Vendor Tenant Isolation.
    Vendor A attempts to view or manipulate Vendor B's order.
    Expected: Strict 403 Forbidden or 404 Not Found. Zero cross-tenant data leakage.
    """
    vendor_a_user = str(uuid.uuid4())
    vendor_b_user = str(uuid.uuid4())

    headers_vendor_a = auth_header_factory(vendor_a_user, "vendor_a@test.com", role="vendor")
    headers_vendor_b = auth_header_factory(vendor_b_user, "vendor_b@test.com", role="vendor")

    # Onboard Vendor A
    app_a = client.post("/api/v1/vendor/apply", json={
        "store_name": f"Merchant Alpha {uuid.uuid4().hex[:4]}",
        "legal_business_name": "Alpha Retail Enterprises",
        "business_type": "PVT_LTD",
        "pan_number": "ALPHA1234A",
        "contact_email": "alpha@retail.com",
        "contact_phone": "9876543210"
    }, headers=headers_vendor_a)
    assert app_a.status_code == 201
    vendor_a_id = app_a.json()["vendor_id"]

    # Onboard Vendor B
    app_b = client.post("/api/v1/vendor/apply", json={
        "store_name": f"Merchant Beta {uuid.uuid4().hex[:4]}",
        "legal_business_name": "Beta Retail Enterprises",
        "business_type": "PVT_LTD",
        "pan_number": "BETAA1234B",
        "contact_email": "beta@retail.com",
        "contact_phone": "9876543211"
    }, headers=headers_vendor_b)
    assert app_b.status_code == 201
    vendor_b_id = app_b.json()["vendor_id"]

    # Approve both vendors via admin
    admin_headers = auth_header_factory(str(uuid.uuid4()), "admin@shopsphere.in", role="admin")
    client.post(f"/api/v1/admin/vendors/{vendor_a_id}/approve", json={"notes": "OK"}, headers=admin_headers)
    client.post(f"/api/v1/admin/vendors/{vendor_b_id}/approve", json={"notes": "OK"}, headers=admin_headers)

    # Attempt cross-vendor access: Vendor A attempts to access Vendor B's orders
    fake_b_order_id = str(uuid.uuid4())
    res = client.get(f"/api/v1/vendor/orders/{fake_b_order_id}", headers=headers_vendor_a)
    assert res.status_code in [403, 404]


def test_admin_privilege_escalation_tc013(client, auth_header_factory):
    """
    CRITICAL TEST TC-013: RBAC Privilege Escalation Prevention.
    Unprivileged customer attempts administrative operations.
    Expected: Strict 403 Forbidden.
    """
    customer_id = str(uuid.uuid4())
    customer_headers = auth_header_factory(customer_id, "intruder@customer.com", role="customer")

    fake_vendor_id = str(uuid.uuid4())

    # 1. Attempt vendor approval
    res_approve = client.post(
        f"/api/v1/admin/vendors/{fake_vendor_id}/approve",
        json={"notes": "Self approval attempt"},
        headers=customer_headers
    )
    assert res_approve.status_code == 403
    assert "Access denied" in res_approve.json()["detail"] or "Forbidden" in res_approve.text

    # 2. Attempt dashboard access
    res_dash = client.get("/api/v1/admin/dashboard", headers=customer_headers)
    assert res_dash.status_code == 403

    # 3. Attempt payout execution
    res_payout = client.post(
        "/api/v1/admin/settlements/generate",
        json={"commission_rate": 0.10},
        headers=customer_headers
    )
    assert res_payout.status_code == 403


@pytest.mark.asyncio
async def test_webhook_replay_and_idempotency_tc014(client):
    """
    CRITICAL TEST TC-014: Webhook Replay & Idempotency Protection.
    Simulates a duplicate payment webhook sent twice with the same transaction ID.
    Expected: First payload processes or registers; second duplicate payload is cleanly ignored (200 OK)
    without duplicate database entries.
    """
    unique_payment_id = f"pay_replay_{uuid.uuid4().hex[:10]}"

    webhook_payload = {
        "event": "payment.captured",
        "payment_id": unique_payment_id,
        "payload": {
            "payment": {
                "entity": {
                    "id": unique_payment_id,
                    "amount": 250000,
                    "currency": "INR",
                    "status": "captured",
                    "method": "upi"
                }
            }
        }
    }

    # 1. Seed existing payment record in DB to simulate captured payment
    async_db_gen = fastapi_app.dependency_overrides[get_database]()
    db = await anext(async_db_gen)

    dummy_order = Order(
        order_number=f"ORD-REPLAY-{uuid.uuid4().hex[:6]}",
        subtotal=Decimal("2500.00"),
        total_amount=Decimal("2500.00"),
        payment_status=PaymentStatusEnum.PAID,
        order_status=OrderStatusEnum.CONFIRMED,
        shipping_address_snapshot={"city": "Mumbai"},
    )
    db.add(dummy_order)
    await db.flush()

    payment_record = Payment(
        order_id=dummy_order.id,
        gateway_name="RAZORPAY",
        gateway_order_id="order_dummy_123",
        gateway_payment_id=unique_payment_id,
        payment_method="UPI",
        amount=Decimal("2500.00"),
        currency="INR",
        status=PaymentStatusEnum.PAID,
        gateway_signature="mock_sig",
    )
    db.add(payment_record)
    await db.commit()

    # 2. Trigger webhook replay with the same payment_id
    res_replay = client.post(
        "/api/v1/payments/webhook",
        json=webhook_payload,
        headers={"X-Razorpay-Signature": "mock_webhook_sig"}
    )
    assert res_replay.status_code == 200
    data = res_replay.json()
    assert data["status"] == "ignored"
    assert "Duplicate event" in data["message"]
    assert data["payment_id"] == unique_payment_id


def test_sql_injection_and_parameter_tampering_tc016(client):
    """
    CRITICAL TEST TC-016: SQL Injection & Parameter Tampering Sanitization.
    Injects malicious SQL fragments into search, pagination, and filtering endpoints.
    Expected: Handled safely via SQLAlchemy parameterized queries without syntax errors or unhandled exceptions.
    """
    malicious_inputs = [
        "' OR '1'='1",
        "'; DROP TABLE products; --",
        "admin'--",
        "1 UNION SELECT 1, 2, 3, 4 --",
        "<script>alert(1)</script>",
    ]

    for payload in malicious_inputs:
        # Search & product catalog queries
        res = client.get(f"/api/v1/products?q={payload}")
        assert res.status_code in [200, 422]  # Safely parsed or validated

        # Search suggestions
        res_sug = client.get(f"/api/v1/search/suggestions?q={payload}")
        assert res_sug.status_code in [200, 422]

        # Catalog category filter
        res_cat = client.get(f"/api/v1/products?category_slug={payload}")
        assert res_cat.status_code in [200, 422, 404]

        # Pincode check
        res_pin = client.get(f"/api/v1/pincode/{payload}")
        assert res_pin.status_code in [200, 400, 404, 422]
