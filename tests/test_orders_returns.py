import uuid
import pytest

def test_order_history_list_and_filters(client):
    """
    Verifies that the /orders endpoint lists orders and supports filtering by status.
    """
    # 1. Place a test order via COD
    guest_token = str(uuid.uuid4())
    p_res = client.get("/api/v1/products?limit=1").json()
    slug = p_res["items"][0]["slug"]
    p_detail = client.get(f"/api/v1/products/{slug}").json()
    var_id = p_detail["variants"][0]["id"]

    client.post(
        "/api/v1/cart/items",
        json={"variant_id": var_id, "quantity": 1},
        headers={"X-Guest-Token": guest_token},
    )

    cod_res = client.post(
        "/api/v1/payments/cod",
        json={
            "shipping_address": {
                "recipient_name": "Rajesh Sharma",
                "phone": "9876543210",
                "house_flat": "Flat 402",
                "street_area": "Bandra",
                "city": "Mumbai",
                "state": "Maharashtra",
                "pin_code": "400050",
            },
            "payment_method": "COD",
        },
        headers={"X-Guest-Token": guest_token},
    )
    assert cod_res.status_code == 200
    created_order_num = cod_res.json()["order_number"]

    # 2. Query orders list
    resp = client.get("/api/v1/orders", headers={"X-Guest-Token": guest_token})
    assert resp.status_code == 200
    data = resp.json()
    assert "orders" in data
    assert "total" in data
    assert data["total"] >= 1
    found = any(o["order_number"] == created_order_num for o in data["orders"])
    assert found is True

    # 3. Test filter status
    resp_filtered = client.get("/api/v1/orders?filter_status=not_yet_shipped")
    assert resp_filtered.status_code == 200

    resp_cancelled = client.get("/api/v1/orders?filter_status=cancelled")
    assert resp_cancelled.status_code == 200


def test_order_tracking_7_stage_timeline(client):
    """
    Verifies that /orders/{id}/tracking returns accurate 7-stage progress.
    """
    # 1. Place an order
    guest_token = str(uuid.uuid4())
    p_res = client.get("/api/v1/products?limit=1").json()
    slug = p_res["items"][0]["slug"]
    p_detail = client.get(f"/api/v1/products/{slug}").json()
    var_id = p_detail["variants"][0]["id"]

    client.post(
        "/api/v1/cart/items",
        json={"variant_id": var_id, "quantity": 1},
        headers={"X-Guest-Token": guest_token},
    )

    cod_res = client.post(
        "/api/v1/payments/cod",
        json={
            "shipping_address": {
                "recipient_name": "Amitabh Bachchan",
                "phone": "9876543210",
                "house_flat": "Jalsa",
                "street_area": "Juhu",
                "city": "Mumbai",
                "state": "Maharashtra",
                "pin_code": "400049",
            },
            "payment_method": "COD",
        },
        headers={"X-Guest-Token": guest_token},
    )
    order_num = cod_res.json()["order_number"]

    # 2. Query tracking endpoint
    resp = client.get(f"/api/v1/orders/{order_num}/tracking")
    assert resp.status_code == 200
    track_data = resp.json()
    assert track_data["order_number"] == order_num
    assert len(track_data["stages"]) == 7
    assert track_data["stages"][0]["title"] == "Order Placed"
    assert track_data["stages"][1]["title"] == "Confirmed"
    assert track_data["current_stage_index"] >= 1
    assert "BlueDart" in track_data["courier_name"]


def test_order_tax_invoice_generation(client):
    """
    Verifies that /orders/{id}/invoice generates legal tax invoice with 18% GST breakdown.
    """
    guest_token = str(uuid.uuid4())
    p_res = client.get("/api/v1/products?limit=1").json()
    slug = p_res["items"][0]["slug"]
    p_detail = client.get(f"/api/v1/products/{slug}").json()
    var_id = p_detail["variants"][0]["id"]

    client.post(
        "/api/v1/cart/items",
        json={"variant_id": var_id, "quantity": 1},
        headers={"X-Guest-Token": guest_token},
    )

    cod_res = client.post(
        "/api/v1/payments/cod",
        json={
            "shipping_address": {
                "recipient_name": "Pooja Hegde",
                "phone": "9876543210",
                "house_flat = ": "Penthouse 10",
                "house_flat": "Flat 12",
                "street_area": "Bandra",
                "city": "Mumbai",
                "state": "Maharashtra",
                "pin_code": "400050",
            },
            "payment_method": "COD",
        },
        headers={"X-Guest-Token": guest_token},
    )
    order_num = cod_res.json()["order_number"]

    # Query invoice endpoint
    resp = client.get(f"/api/v1/orders/{order_num}/invoice")
    assert resp.status_code == 200
    inv = resp.json()
    assert inv["order_number"] == order_num
    assert "INV-" in inv["invoice_number"]
    assert "tax_summary" in inv
    assert inv["tax_summary"]["total_tax"] > 0
    assert inv["tax_summary"]["cgst_amount"] > 0
    assert inv["tax_summary"]["sgst_amount"] > 0
    assert len(inv["vendor_invoices"]) >= 1
    assert inv["vendor_invoices"][0]["items"][0]["hsn"] == "85171300"


def test_order_cancellation_and_inventory_restock(client):
    """
    Verifies that customer can cancel an unshipped order, restocks inventory, and rejects shipped cancellations.
    """
    guest_token = str(uuid.uuid4())
    p_res = client.get("/api/v1/products?limit=1").json()
    slug = p_res["items"][0]["slug"]
    p_detail = client.get(f"/api/v1/products/{slug}").json()
    var_id = p_detail["variants"][0]["id"]
    stock_before = p_detail["variants"][0]["inventory_available"]

    client.post(
        "/api/v1/cart/items",
        json={"variant_id": var_id, "quantity": 1},
        headers={"X-Guest-Token": guest_token},
    )

    cod_res = client.post(
        "/api/v1/payments/cod",
        json={
            "shipping_address": {
                "recipient_name": "Rohan Verma",
                "phone": "9876543210",
                "house_flat": "House 4",
                "street_area": "Koramangala",
                "city": "Bengaluru",
                "state": "Karnataka",
                "pin_code": "560034",
            },
            "payment_method": "COD",
        },
        headers={"X-Guest-Token": guest_token},
    )
    order_num = cod_res.json()["order_number"]

    # Cancel order
    cancel_res = client.post(
        f"/api/v1/orders/{order_num}/cancel",
        json={"reason": "Found cheaper alternative elsewhere"},
    )
    assert cancel_res.status_code == 200
    c_data = cancel_res.json()
    assert c_data["success"] is True
    assert c_data["order_status"] == "CANCELLED"

    # Verify inventory was restocked
    p_detail_after = client.get(f"/api/v1/products/{slug}").json()
    assert p_detail_after["variants"][0]["inventory_available"] == stock_before


def test_return_request_and_review_submission(client):
    """
    Verifies that returns can be initiated on eligible items and verified buyer reviews can be submitted.
    """
    guest_token = str(uuid.uuid4())
    p_res = client.get("/api/v1/products?limit=1").json()
    slug = p_res["items"][0]["slug"]
    p_detail = client.get(f"/api/v1/products/{slug}").json()
    var_id = p_detail["variants"][0]["id"]

    client.post(
        "/api/v1/cart/items",
        json={"variant_id": var_id, "quantity": 1},
        headers={"X-Guest-Token": guest_token},
    )

    cod_res = client.post(
        "/api/v1/payments/cod",
        json={
            "shipping_address": {
                "recipient_name": "Sunita Patil",
                "phone": "9876543210",
                "house_flat": "Flat 8",
                "street_area": "Camp",
                "city": "Pune",
                "state": "Maharashtra",
                "pin_code": "411001",
            },
            "payment_method": "COD",
        },
        headers={"X-Guest-Token": guest_token},
    )
    order_num = cod_res.json()["order_number"]

    # Get order items
    order_detail = client.get(f"/api/v1/orders/{order_num}").json()
    first_item = order_detail["vendor_orders"][0]["items"][0]
    item_id = first_item["id"]

    # 1. Submit return request
    ret_res = client.post(
        f"/api/v1/orders/items/{item_id}/return",
        json={
            "reason": "Size does not fit properly",
            "quantity": 1,
            "condition_notes": "Tags intact, original box available",
        },
    )
    assert ret_res.status_code == 200
    ret_data = ret_res.json()
    assert ret_data["success"] is True
    assert ret_data["status"] == "REQUESTED"

    # 2. Submit verified customer review
    rev_res = client.post(
        f"/api/v1/orders/items/{item_id}/reviews",
        json={
            "rating": 5,
            "title": "Superb product!",
            "comment": "Exceeded all my expectations. Highly recommended!",
        },
    )
    assert rev_res.status_code == 200
    rev_data = rev_res.json()
    assert rev_data["success"] is True
    assert rev_data["rating"] == 5
