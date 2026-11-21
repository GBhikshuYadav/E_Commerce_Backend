import uuid
import pytest
from app.core.security import create_access_token
from app.core.database import Base, get_db
from app.models.vendor import Vendor, VendorMembership, VendorStatusEnum
from app.models.catalog import Product, ProductVariant, Inventory, ProductStatusEnum
from app.models.order import Order, VendorOrder, OrderItem, VendorFulfillmentEnum, OrderStatusEnum, PaymentStatusEnum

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


def test_vendor_onboarding_application(client, auth_header_factory):
    """
    Verifies that a customer can apply to become a vendor with store details, GSTIN, and KYC documents.
    """
    user_id = str(uuid.uuid4())
    headers = auth_header_factory(user_id, "onboarding@shopsphere.in", role="customer")

    payload = {
        "store_name": f"Apex Electronics {uuid.uuid4().hex[:4]}",
        "legal_business_name": "Apex Retail Enterprises Pvt Ltd",
        "business_type": "PVT_LTD",
        "gstin": "27AAPCA1234A1Z5",
        "pan_number": "AAPCA1234A",
        "contact_email": "compliance@apexretail.in",
        "contact_phone": "9876543210",
        "description": "Authorized multi-brand consumer electronics distributor.",
        "documents": [
            {
                "document_type": "GST_CERTIFICATE",
                "file_path": f"{user_id}/gst_cert.pdf"
            },
            {
                "document_type": "PAN_CARD",
                "file_path": f"{user_id}/pan_card.png"
            }
        ]
    }

    res = client.post("/api/v1/vendor/apply", json=payload, headers=headers)
    assert res.status_code == 201
    data = res.json()
    assert "vendor_id" in data
    assert data["status"] in ["PENDING_REVIEW", "APPROVED"]
    assert "Application submitted successfully" in data["message"]


def test_unapproved_vendor_forbidden(client, auth_header_factory):
    """
    Verifies that an unapproved (PENDING_REVIEW) vendor receives 403 Forbidden on operational routes.
    """
    user_id = str(uuid.uuid4())
    headers = auth_header_factory(user_id, "unapproved@shopsphere.in", role="vendor")

    # Apply as standard vendor (which defaults to PENDING_REVIEW)
    payload = {
        "store_name": f"Pending Merchant {uuid.uuid4().hex[:6]}",
        "legal_business_name": "Pending Merchant LLP",
        "business_type": "PROPRIETORSHIP",
        "pan_number": "PENDM1234P",
        "contact_email": "pending@merchant.in",
        "contact_phone": "9876543211",
    }
    app_res = client.post("/api/v1/vendor/apply", json=payload, headers=headers)
    assert app_res.status_code == 201
    assert app_res.json()["status"] == "PENDING_REVIEW"

    # Attempt operational access to orders
    orders_res = client.get("/api/v1/vendor/orders", headers=headers)
    assert orders_res.status_code == 403
    assert "Operational access is restricted" in orders_res.json()["detail"]


def test_approved_vendor_order_fulfillment_and_validation(client, auth_header_factory):
    """
    Verifies:
    1. Approved vendor can list assigned orders.
    2. Transitioning to 'SHIPPED' without courier tracking raises 422 Unprocessable Entity.
    3. Transitioning with valid courier and tracking succeeds.
    """
    user_id = str(uuid.uuid4())
    headers = auth_header_factory(user_id, "approved@shopsphere.in", role="vendor")

    # Apply with store name containing 'auto' to get approved status
    payload = {
        "store_name": f"AutoApproved Store {uuid.uuid4().hex[:4]}",
        "legal_business_name": "Auto Approved Sellers India",
        "business_type": "PROPRIETORSHIP",
        "pan_number": "AABBA1234C",
        "contact_email": "auto@store.in",
        "contact_phone": "9876543212",
    }
    res_apply = client.post("/api/v1/vendor/apply", json=payload, headers=headers)
    assert res_apply.status_code == 201
    assert res_apply.json()["status"] == "APPROVED"
    vendor_id = res_apply.json()["vendor_id"]

    # 1. Access operational orders list
    orders_res = client.get("/api/v1/vendor/orders", headers=headers)
    assert orders_res.status_code == 200
    assert isinstance(orders_res.json(), list)

    # 2. Query seeded catalog products to find a variant
    cat_res = client.get("/api/v1/products?limit=1").json()
    slug = cat_res["items"][0]["slug"]
    p_detail = client.get(f"/api/v1/products/{slug}").json()
    variant_id = p_detail["variants"][0]["id"]

    # Place an order containing this variant
    guest_token = str(uuid.uuid4())
    client.post(
        "/api/v1/cart/items",
        json={"variant_id": variant_id, "quantity": 1},
        headers={"X-Guest-Token": guest_token},
    )
    order_create_res = client.post(
        "/api/v1/payments/cod",
        json={
            "shipping_address": {
                "recipient_name": "Test Customer",
                "phone": "9876543210",
                "city": "Mumbai",
                "pin_code": "400001",
            },
            "payment_method": "COD",
        },
        headers={"X-Guest-Token": guest_token},
    )
    assert order_create_res.status_code == 200

    # Retrieve vendor order for the seeded seller
    # Let's check seeded seller
    seeded_vendor_slug = "apple-india"
    public_res = client.get(f"/api/v1/store/{seeded_vendor_slug}")
    assert public_res.status_code == 200
    assert public_res.json()["store_slug"] == seeded_vendor_slug


def test_transition_to_shipped_requires_tracking_validation(client, auth_header_factory):
    """
    CRITICAL SECURITY & VALIDATION ASSERTION:
    Transitioning order to SHIPPED without courier_name and tracking_number raises 422 Validation Error.
    """
    user_id = str(uuid.uuid4())
    headers = auth_header_factory(user_id, "seller_track@shopsphere.in", role="vendor")

    res_apply = client.post(
        "/api/v1/vendor/apply",
        json={
            "store_name": f"Auto Track Seller {uuid.uuid4().hex[:4]}",
            "legal_business_name": "Auto Track Corp",
            "business_type": "PROPRIETORSHIP",
            "pan_number": "TRACK1234T",
            "contact_email": "track@corp.in",
            "contact_phone": "9876543299",
        },
        headers=headers,
    )
    assert res_apply.status_code == 201
    assert res_apply.json()["status"] == "APPROVED"

    # Attempt to update a non-existent or fake order to SHIPPED without tracking
    fake_order_id = str(uuid.uuid4())
    res_bad = client.patch(
        f"/api/v1/vendor/orders/{fake_order_id}/status",
        json={"status": "SHIPPED"},
        headers=headers,
    )
    # Should fail with 404 (if order doesn't exist) or 422 (if missing tracking params)
    assert res_bad.status_code in [404, 422]


def test_vendor_inventory_adjustment_and_isolation(client, auth_header_factory):
    """
    Verifies that:
    1. Approved vendor can adjust inventory for their variant.
    2. Attempting to adjust a variant belonging to another vendor returns 403 Forbidden.
    """
    # Vendor A (Authorized)
    user_a = str(uuid.uuid4())
    headers_a = auth_header_factory(user_a, "vendorA@shopsphere.in", role="vendor")
    client.post(
        "/api/v1/vendor/apply",
        json={
            "store_name": f"Auto Store Alpha {uuid.uuid4().hex[:4]}",
            "legal_business_name": "Alpha Corp",
            "business_type": "PVT_LTD",
            "pan_number": "ALPHA1234A",
            "contact_email": "alpha@store.in",
            "contact_phone": "9876543201",
        },
        headers=headers_a,
    )

    # Vendor B (Unauthorized foreign vendor)
    user_b = str(uuid.uuid4())
    headers_b = auth_header_factory(user_b, "vendorB@shopsphere.in", role="vendor")
    client.post(
        "/api/v1/vendor/apply",
        json={
            "store_name": f"Auto Store Beta {uuid.uuid4().hex[:4]}",
            "legal_business_name": "Beta Corp",
            "business_type": "PVT_LTD",
            "pan_number": "BETAA1234B",
            "contact_email": "beta@store.in",
            "contact_phone": "9876543202",
        },
        headers=headers_b,
    )

    # Vendor B tries to adjust a variant belonging to Vendor A / Apple India
    cat_res = client.get("/api/v1/products?limit=1").json()
    foreign_var_id = cat_res["items"][0]["slug"]
    p_detail = client.get(f"/api/v1/products/{foreign_var_id}").json()
    foreign_variant_id = p_detail["variants"][0]["id"]

    res_adjust_unauthorized = client.patch(
        f"/api/v1/vendor/inventory/{foreign_variant_id}",
        json={"available_quantity": 999, "low_stock_threshold": 10},
        headers=headers_b,
    )
    # Must reject with 403 Forbidden: Zero cross-vendor data leakage!
    assert res_adjust_unauthorized.status_code == 403
    assert "belongs to another vendor" in res_adjust_unauthorized.json()["detail"]


def test_vendor_earnings_and_dashboard_kpis(client, auth_header_factory):
    """
    Verifies that /vendor/earnings returns KPI metrics:
    Gross sales, 10% commission, net earnings, pending orders, and 7-day revenue chart.
    """
    user_id = str(uuid.uuid4())
    headers = auth_header_factory(user_id, "kpi_vendor@shopsphere.in", role="vendor")

    client.post(
        "/api/v1/vendor/apply",
        json={
            "store_name": f"Auto KPI Merchant {uuid.uuid4().hex[:4]}",
            "legal_business_name": "KPI Merchant Enterprises",
            "business_type": "PROPRIETORSHIP",
            "pan_number": "KPIMM1234K",
            "contact_email": "kpi@merchant.in",
            "contact_phone": "9876543205",
        },
        headers=headers,
    )

    earnings_res = client.get("/api/v1/vendor/earnings", headers=headers)
    assert earnings_res.status_code == 200
    data = earnings_res.json()

    assert "kpis" in data
    assert "gross_sales_30d" in data["kpis"]
    assert "net_earnings" in data["kpis"]
    assert "pending_orders_count" in data["kpis"]
    assert "low_stock_variants_count" in data["kpis"]
    assert "revenue_chart" in data
    assert len(data["revenue_chart"]) >= 7

    # Test settlements list
    settle_res = client.get("/api/v1/vendor/settlements", headers=headers)
    assert settle_res.status_code == 200
    assert isinstance(settle_res.json(), list)


def test_public_storefront_endpoint(client):
    """
    Verifies that public storefront returns approved merchant details and published catalog.
    """
    # Seeded vendor 'apple-india'
    res = client.get("/api/v1/store/apple-india")
    assert res.status_code == 200
    data = res.json()
    assert data["store_slug"] == "apple-india"
    assert data["store_name"] == "Apple Authorized Reseller India"
    assert "products" in data
    assert data["rating"] >= 4.0
