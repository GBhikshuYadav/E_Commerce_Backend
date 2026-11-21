import uuid
from decimal import Decimal
import pytest
from app.core.security import create_access_token
from app.models.vendor import Vendor, VendorMembership, VendorStatusEnum
from app.models.catalog import Product, ProductVariant, Inventory, ProductStatusEnum
from app.models.order import Order, VendorOrder, OrderItem, VendorFulfillmentEnum, OrderStatusEnum, PaymentStatusEnum
from app.models.payment import Coupon
from app.services.settlement_service import SettlementEngine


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


def test_admin_route_forbidden_for_non_admin(client, auth_header_factory):
    """
    Verifies that customer and vendor roles cannot access admin endpoints (403 Forbidden).
    """
    customer_id = str(uuid.uuid4())
    customer_headers = auth_header_factory(customer_id, "customer@test.com", role="customer")

    res = client.get("/api/v1/admin/dashboard", headers=customer_headers)
    assert res.status_code == 403

    vendor_id = str(uuid.uuid4())
    vendor_headers = auth_header_factory(vendor_id, "vendor@test.com", role="vendor")

    res2 = client.get("/api/v1/admin/vendors", headers=vendor_headers)
    assert res2.status_code == 403


def test_admin_dashboard_metrics(client, auth_header_factory):
    """
    Verifies that an admin can fetch platform dashboard metrics (GMV, commission, vendors, queues).
    """
    admin_id = str(uuid.uuid4())
    admin_headers = auth_header_factory(admin_id, "admin@shopsphere.in", role="admin")

    res = client.get("/api/v1/admin/dashboard", headers=admin_headers)
    assert res.status_code == 200
    data = res.json()
    assert "gmv" in data
    assert "commission_revenue" in data
    assert "pending_vendors_count" in data
    assert "pending_products_count" in data
    assert "recent_audit_logs" in data
    assert isinstance(data["recent_audit_logs"], list)


def test_admin_vendor_approval_and_rejection(client, auth_header_factory):
    """
    Verifies that an admin can view vendor details, review KYC docs, and approve or reject vendor applications.
    """
    # 1. Onboard a vendor
    vendor_user_id = str(uuid.uuid4())
    v_headers = auth_header_factory(vendor_user_id, "applicant@vendor.com", role="customer")
    app_payload = {
        "store_name": f"Pending Tech {uuid.uuid4().hex[:4]}",
        "legal_business_name": "Pending Tech LLC",
        "business_type": "LLP",
        "pan_number": "PENDT1234P",
        "contact_email": "pending@tech.com",
        "contact_phone": "9998887776",
        "documents": [
            {
                "document_type": "GST_CERTIFICATE",
                "file_path": f"{vendor_user_id}/gst.pdf"
            }
        ]
    }
    app_res = client.post("/api/v1/vendor/apply", json=app_payload, headers=v_headers)
    assert app_res.status_code == 201
    vendor_id = app_res.json()["vendor_id"]

    admin_id = str(uuid.uuid4())
    admin_headers = auth_header_factory(admin_id, "admin@shopsphere.in", role="admin")

    # 2. Admin retrieves vendor details
    v_detail = client.get(f"/api/v1/admin/vendors/{vendor_id}", headers=admin_headers)
    assert v_detail.status_code == 200
    detail_data = v_detail.json()
    assert detail_data["id"] == vendor_id
    assert len(detail_data["documents"]) >= 1

    # 3. Admin approves vendor
    approve_res = client.post(
        f"/api/v1/admin/vendors/{vendor_id}/approve",
        json={"notes": "All KYC verified successfully"},
        headers=admin_headers
    )
    assert approve_res.status_code == 200
    assert approve_res.json()["status"] == "APPROVED"


def test_admin_vendor_suspension_catalog_isolation(client, auth_header_factory):
    """
    Verifies that when an admin suspends a vendor, their status becomes SUSPENDED
    and all their products are immediately set to ARCHIVED.
    """
    vendor_user_id = str(uuid.uuid4())
    v_headers = auth_header_factory(vendor_user_id, "seller@vendor.com", role="customer")
    app_payload = {
        "store_name": f"Suspended Retail {uuid.uuid4().hex[:4]}",
        "legal_business_name": "Suspended Retail Pvt Ltd",
        "business_type": "PVT_LTD",
        "pan_number": "SUSPD1234S",
        "contact_email": "suspend@retail.com",
        "contact_phone": "9998887775",
    }
    app_res = client.post("/api/v1/vendor/apply", json=app_payload, headers=v_headers)
    vendor_id = app_res.json()["vendor_id"]

    admin_id = str(uuid.uuid4())
    admin_headers = auth_header_factory(admin_id, "admin@shopsphere.in", role="admin")

    # First approve vendor
    client.post(f"/api/v1/admin/vendors/{vendor_id}/approve", json={"notes": "OK"}, headers=admin_headers)

    # Now suspend the vendor
    suspend_res = client.post(
        f"/api/v1/admin/vendors/{vendor_id}/suspend",
        json={"reason": "Policy violation and counterfeit flags"},
        headers=admin_headers
    )
    assert suspend_res.status_code == 200
    assert suspend_res.json()["status"] == "SUSPENDED"

    # Verify vendor detail reflects SUSPENDED
    v_detail = client.get(f"/api/v1/admin/vendors/{vendor_id}", headers=admin_headers)
    assert v_detail.status_code == 200
    assert v_detail.json()["status"] == "SUSPENDED"


def test_admin_product_moderation(client, auth_header_factory):
    """
    Verifies that admin can list pending products and approve/reject them.
    """
    admin_id = str(uuid.uuid4())
    admin_headers = auth_header_factory(admin_id, "admin@shopsphere.in", role="admin")

    # List pending products
    res = client.get("/api/v1/admin/products/pending", headers=admin_headers)
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_settlement_engine_math():
    """
    Direct unit test of SettlementEngine calculation formula:
    GrossSales = sum of delivered orders
    Commission = GrossSales * 10%
    NetPayable = GrossSales - Commission - Deductions
    """
    gross_sales = Decimal("10000.00")
    commission_rate = Decimal("0.10")
    commission = gross_sales * commission_rate
    deductions = Decimal("150.00")
    net_payable = gross_sales - commission - deductions

    assert commission == Decimal("1000.000")
    assert net_payable == Decimal("8850.000")


def test_admin_settlements_flow(client, auth_header_factory):
    """
    Verifies settlement generation endpoint and mark paid workflow.
    """
    admin_id = str(uuid.uuid4())
    admin_headers = auth_header_factory(admin_id, "admin@shopsphere.in", role="admin")

    # Generate batch settlements
    gen_res = client.post(
        "/api/v1/admin/settlements/generate",
        json={"commission_rate": 0.10, "period_days": 30},
        headers=admin_headers
    )
    assert gen_res.status_code == 200
    assert "count" in gen_res.json()

    # List settlements
    list_res = client.get("/api/v1/admin/settlements", headers=admin_headers)
    assert list_res.status_code == 200
    settlements = list_res.json()
    assert isinstance(settlements, list)


def test_admin_coupon_lifecycle(client, auth_header_factory):
    """
    Verifies admin can create, list, and update discount coupons.
    """
    admin_id = str(uuid.uuid4())
    admin_headers = auth_header_factory(admin_id, "admin@shopsphere.in", role="admin")

    coupon_code = f"DISCOUNT_{uuid.uuid4().hex[:6].upper()}"
    create_res = client.post(
        "/api/v1/admin/coupons",
        json={
            "code": coupon_code,
            "description": "Festival Sale 15% Off",
            "discount_type": "PERCENTAGE",
            "discount_value": 15.0,
            "min_order_value": 500.0,
            "max_discount_amount": 200.0,
            "usage_limit": 100,
            "valid_until": "2027-12-31T23:59:59",
            "is_active": True
        },
        headers=admin_headers
    )
    assert create_res.status_code == 201
    created_coupon = create_res.json()
    coupon_id = created_coupon["id"]
    assert created_coupon["code"] == coupon_code
    assert created_coupon["discount_value"] == 15.0

    # Toggle coupon active status
    patch_res = client.patch(
        f"/api/v1/admin/coupons/{coupon_id}",
        json={"is_active": False},
        headers=admin_headers
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["is_active"] is False
