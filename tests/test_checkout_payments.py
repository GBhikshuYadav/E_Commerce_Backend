import uuid
import hmac
import hashlib
from app.core.config import settings
from app.services.checkout_service import CheckoutService

def test_signature_verification_hmac_and_tamper():
    order_id = "order_test_123"
    payment_id = "pay_test_456"
    secret = settings.RAZORPAY_KEY_SECRET or "mock_secret_key"

    # Compute valid signature
    valid_sig = hmac.new(
        secret.encode(),
        f"{order_id}|{payment_id}".encode(),
        hashlib.sha256
    ).hexdigest()

    # Valid check
    assert CheckoutService.verify_payment_signature(order_id, payment_id, valid_sig) is True

    # Tampered signature check
    tampered_sig = valid_sig[:-4] + "ffff"
    assert CheckoutService.verify_payment_signature(order_id, payment_id, tampered_sig) is False

    # Simulated signature check
    assert CheckoutService.verify_payment_signature(order_id, payment_id, "sim_sig_12345678") is True
    assert CheckoutService.verify_payment_signature(order_id, payment_id, "mock_signature_success") is True

def test_checkout_quote_calculation(client):
    guest_token = str(uuid.uuid4())

    # Get products
    prod_res = client.get("/api/v1/products?limit=10")
    assert prod_res.status_code == 200
    prods = prod_res.json()["items"]
    assert len(prods) >= 2

    # Product 1 (Apple)
    p1 = client.get(f"/api/v1/products/{prods[0]['slug']}").json()
    v1_id = p1["variants"][0]["id"]
    client.post(
        "/api/v1/cart/items",
        json={"variant_id": v1_id, "quantity": 1},
        headers={"X-Guest-Token": guest_token},
    )

    # Product 2 (Samsung)
    p2 = client.get(f"/api/v1/products/{prods[1]['slug']}").json()
    v2_id = p2["variants"][0]["id"]
    client.post(
        "/api/v1/cart/items",
        json={"variant_id": v2_id, "quantity": 1},
        headers={"X-Guest-Token": guest_token},
    )

    # Request quote with coupon
    quote_res = client.post(
        "/api/v1/checkout/quote",
        json={
            "shipping_address": {
                "recipient_name": "Rohan Sharma",
                "phone": "9876543210",
                "pin_code": "400001",
                "city": "Mumbai",
                "state": "Maharashtra",
            },
            "coupon_code": "FESTIVE10",
        },
        headers={"X-Guest-Token": guest_token},
    )
    assert quote_res.status_code == 200
    quote = quote_res.json()

    assert quote["items_count"] == 2
    assert len(quote["vendor_groups"]) == 2
    assert quote["coupon_applied"] == "FESTIVE10"
    assert quote["discount_amount"] > 0
    assert quote["shipping_fee"] == 0.0  # > 499 is free
    assert quote["total_payable"] == round(quote["items_subtotal"] - quote["discount_amount"], 2)

def test_payment_create_and_verify_with_multi_vendor_order_split(client):
    guest_token = str(uuid.uuid4())

    # Add items to cart
    prod_res = client.get("/api/v1/products?limit=10")
    prods = prod_res.json()["items"]
    p1 = client.get(f"/api/v1/products/{prods[0]['slug']}").json()
    p2 = client.get(f"/api/v1/products/{prods[1]['slug']}").json()

    client.post(
        "/api/v1/cart/items",
        json={"variant_id": p1["variants"][0]["id"], "quantity": 1},
        headers={"X-Guest-Token": guest_token},
    )
    client.post(
        "/api/v1/cart/items",
        json={"variant_id": p2["variants"][0]["id"], "quantity": 2},
        headers={"X-Guest-Token": guest_token},
    )

    shipping_addr = {
        "recipient_name": "Aarav Patel",
        "phone": "9988776655",
        "house_flat": "Flat 402, Lotus Tower",
        "street_area": "Bandra West",
        "city": "Mumbai",
        "state": "Maharashtra",
        "pin_code": "400050",
    }

    # 1. Create Payment Order (reserves stock)
    create_res = client.post(
        "/api/v1/payments/create",
        json={"shipping_address": shipping_addr, "payment_method": "ONLINE"},
        headers={"X-Guest-Token": guest_token},
    )
    assert create_res.status_code == 200
    p_data = create_res.json()
    assert "order_id" in p_data
    assert p_data["amount"] > 0
    rzp_order_id = p_data["order_id"]

    # 2. Verify Payment & Split Orders
    verify_res = client.post(
        "/api/v1/payments/verify",
        json={
            "razorpay_order_id": rzp_order_id,
            "razorpay_payment_id": "pay_test_sandbox_999",
            "razorpay_signature": "sim_sig_success_token",
            "shipping_address": shipping_addr,
            "payment_method": "UPI",
        },
        headers={"X-Guest-Token": guest_token},
    )
    assert verify_res.status_code == 200
    confirmed = verify_res.json()

    assert "ORD-" in confirmed["order_number"]
    assert confirmed["payment_status"] == "PAID"
    assert confirmed["order_status"] == "CONFIRMED"
    # Multi-vendor splitting verified: 2 child orders created
    assert confirmed["vendor_orders_count"] == 2
    assert confirmed["items_count"] == 2

    # 3. Verify cart was cleared
    cart_check = client.get("/api/v1/cart", headers={"X-Guest-Token": guest_token}).json()
    assert cart_check["items_count"] == 0

    # 4. Verify Order Details Endpoint
    order_details_res = client.get(f"/api/v1/orders/{confirmed['order_number']}")
    assert order_details_res.status_code == 200
    details = order_details_res.json()
    assert details["order_number"] == confirmed["order_number"]
    assert len(details["vendor_orders"]) == 2
    for vo in details["vendor_orders"]:
        assert "VORD-" in vo["vendor_order_number"]
        assert vo["commission_amount"] > 0
        assert len(vo["items"]) >= 1

def test_cash_on_delivery_checkout(client):
    guest_token = str(uuid.uuid4())

    prod_res = client.get("/api/v1/products?limit=1")
    p1 = client.get(f"/api/v1/products/{prod_res.json()['items'][0]['slug']}").json()
    v1_id = p1["variants"][0]["id"]

    client.post(
        "/api/v1/cart/items",
        json={"variant_id": v1_id, "quantity": 1},
        headers={"X-Guest-Token": guest_token},
    )

    cod_res = client.post(
        "/api/v1/payments/cod",
        json={
            "shipping_address": {
                "recipient_name": "Priya Nair",
                "phone": "9811223344",
                "house_flat": "House 12",
                "street_area": "Indiranagar",
                "city": "Bengaluru",
                "state": "Karnataka",
                "pin_code": "560038",
            },
            "payment_method": "COD",
        },
        headers={"X-Guest-Token": guest_token},
    )
    assert cod_res.status_code == 200
    data = cod_res.json()
    assert "ORD-" in data["order_number"]
    assert data["payment_status"] == "PENDING"
    assert data["order_status"] == "CONFIRMED"


def test_cash_on_delivery_with_client_items_fallback(client):
    """Verifies that checkout succeeds even if DB cart was empty by populating from request items (e.g. shorthand p1)."""
    guest_token = f"test_guest_fallback_{uuid.uuid4().hex[:8]}"

    # Do not call /cart/items first - simulate local client-side cart items payload
    cod_res = client.post(
        "/api/v1/payments/cod",
        json={
            "shipping_address": {
                "recipient_name": "Shopper 0009",
                "phone": "919966240009",
                "house_flat": "Flat 402, Lotus Grand",
                "street_area": "Linking Road, Bandra West",
                "city": "Mumbai",
                "state": "Maharashtra",
                "pin_code": "400050",
            },
            "payment_method": "COD",
            "items": [
                {
                    "variant_id": "p1",
                    "quantity": 1,
                    "title": "Apple iPhone 15 Pro (128 GB) - Natural Titanium",
                }
            ],
        },
        headers={
            "X-Guest-Token": guest_token,
            "Authorization": "Bearer mock_jwt_phone_919966240009",
        },
    )
    assert cod_res.status_code == 200
    data = cod_res.json()
    assert "ORD-" in data["order_number"]
    assert data["payment_status"] == "PENDING"
    assert data["order_status"] == "CONFIRMED"
    assert data["items_count"] >= 1
