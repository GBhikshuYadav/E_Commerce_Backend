import uuid
import pytest
from app.core.security import create_access_token

def test_get_empty_cart_creates_guest_cart(client):
    guest_token = str(uuid.uuid4())
    res = client.get("/api/v1/cart", headers={"X-Guest-Token": guest_token})
    assert res.status_code == 200
    data = res.json()
    assert "id" in data
    assert data["items"] == []
    assert data["items_count"] == 0
    assert data["items_subtotal"] == 0.0
    assert data["shipping_fee"] == 0.0
    assert data["estimated_total"] == 0.0

def test_add_items_multi_vendor_grouping(client):
    guest_token = str(uuid.uuid4())

    # Get product list to extract variants from multiple vendors
    prod_res = client.get("/api/v1/products?limit=10")
    assert prod_res.status_code == 200
    prods = prod_res.json()["items"]
    assert len(prods) >= 2

    # Pick two products from different vendors
    p1_prod = prods[0]
    p2_prod = next((p for p in prods[1:] if p.get("vendor_name") != p1_prod.get("vendor_name")), prods[1])

    # Get details for first product
    p1_res = client.get(f"/api/v1/products/{p1_prod['slug']}")
    assert p1_res.status_code == 200
    p1_data = p1_res.json()
    v1_id = p1_data["variants"][0]["id"]
    v1_price = p1_data["variants"][0]["selling_price"]

    # Get details for second product (from different vendor)
    p2_res = client.get(f"/api/v1/products/{p2_prod['slug']}")
    assert p2_res.status_code == 200
    p2_data = p2_res.json()
    v2_id = p2_data["variants"][0]["id"]
    v2_price = p2_data["variants"][0]["selling_price"]

    # Add item from Vendor 1
    add1 = client.post(
        "/api/v1/cart/items",
        json={"variant_id": v1_id, "quantity": 1},
        headers={"X-Guest-Token": guest_token},
    )
    assert add1.status_code == 200
    data1 = add1.json()
    assert data1["items_count"] == 1
    assert len(data1["items"]) == 1
    assert len(data1["vendor_groups"]) == 1

    # Add item from Vendor 2
    add2 = client.post(
        "/api/v1/cart/items",
        json={"variant_id": v2_id, "quantity": 2},
        headers={"X-Guest-Token": guest_token},
    )
    assert add2.status_code == 200
    data2 = add2.json()
    assert data2["items_count"] == 3
    assert len(data2["items"]) == 2
    # Verify multi-vendor groups
    assert len(data2["vendor_groups"]) == 2

    expected_subtotal = round(v1_price * 1 + v2_price * 2, 2)
    assert data2["items_subtotal"] == expected_subtotal
    assert data2["shipping_fee"] == 0.0  # > 499 is free
    assert data2["estimated_total"] == expected_subtotal

def test_stock_limit_enforcement(client):
    guest_token = str(uuid.uuid4())
    prod_res = client.get("/api/v1/products?limit=1")
    p_data = client.get(f"/api/v1/products/{prod_res.json()['items'][0]['slug']}").json()
    v_id = p_data["variants"][0]["id"]

    # Attempt to add 9999 items (exceeding stock)
    res = client.post(
        "/api/v1/cart/items",
        json={"variant_id": v_id, "quantity": 9999},
        headers={"X-Guest-Token": guest_token},
    )
    assert res.status_code == 400
    assert "exceeds available stock" in res.json()["detail"].lower()

def test_update_quantity_and_delete(client):
    guest_token = str(uuid.uuid4())
    prod_res = client.get("/api/v1/products?limit=1")
    p_data = client.get(f"/api/v1/products/{prod_res.json()['items'][0]['slug']}").json()
    v_id = p_data["variants"][0]["id"]

    # Add 1 item
    cart = client.post(
        "/api/v1/cart/items",
        json={"variant_id": v_id, "quantity": 1},
        headers={"X-Guest-Token": guest_token},
    ).json()
    item_id = cart["items"][0]["id"]

    # Increment quantity to 3
    res_update = client.patch(
        f"/api/v1/cart/items/{item_id}",
        json={"quantity": 3},
        headers={"X-Guest-Token": guest_token},
    )
    assert res_update.status_code == 200
    assert res_update.json()["items"][0]["quantity"] == 3
    assert res_update.json()["items_count"] == 3

    # Decrement quantity to 0 (auto-deletes)
    res_zero = client.patch(
        f"/api/v1/cart/items/{item_id}",
        json={"quantity": 0},
        headers={"X-Guest-Token": guest_token},
    )
    assert res_zero.status_code == 200
    assert len(res_zero.json()["items"]) == 0
    assert res_zero.json()["items_count"] == 0

def test_delete_cart_item_explicit(client):
    guest_token = str(uuid.uuid4())
    prod_res = client.get("/api/v1/products?limit=1")
    p_data = client.get(f"/api/v1/products/{prod_res.json()['items'][0]['slug']}").json()
    v_id = p_data["variants"][0]["id"]

    cart = client.post(
        "/api/v1/cart/items",
        json={"variant_id": v_id, "quantity": 1},
        headers={"X-Guest-Token": guest_token},
    ).json()
    item_id = cart["items"][0]["id"]

    res_del = client.delete(
        f"/api/v1/cart/items/{item_id}",
        headers={"X-Guest-Token": guest_token},
    )
    assert res_del.status_code == 200
    assert len(res_del.json()["items"]) == 0

def test_merge_guest_cart_into_authenticated_user(client):
    guest_token = str(uuid.uuid4())
    prod_res = client.get("/api/v1/products?limit=1")
    p_data = client.get(f"/api/v1/products/{prod_res.json()['items'][0]['slug']}").json()
    v_id = p_data["variants"][0]["id"]

    # 1. Guest adds item
    client.post(
        "/api/v1/cart/items",
        json={"variant_id": v_id, "quantity": 2},
        headers={"X-Guest-Token": guest_token},
    )

    # 2. Authenticated customer logs in
    user_id = str(uuid.uuid4())
    token = create_access_token({"sub": user_id, "role": "customer", "email": "shopper@test.com"})

    # 3. Call merge endpoint
    merge_res = client.post(
        "/api/v1/cart/merge",
        json={"guest_token": guest_token},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert merge_res.status_code == 200
    merged_data = merge_res.json()
    assert merged_data["items_count"] == 2
    assert len(merged_data["items"]) == 1

    # 4. Verify guest cart is now cleared
    guest_cart = client.get("/api/v1/cart", headers={"X-Guest-Token": guest_token}).json()
    assert guest_cart["items_count"] == 0

def test_wishlist_toggle_and_get(client):
    user_id = str(uuid.uuid4())
    token = create_access_token({"sub": user_id, "role": "customer", "email": "wishlist_user@test.com"})

    prod_res = client.get("/api/v1/products?limit=1")
    product_id = prod_res.json()["items"][0]["id"]

    # Toggle: Add
    add_res = client.post(
        "/api/v1/wishlist/toggle",
        json={"product_id": product_id},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert add_res.status_code == 200
    assert add_res.json()["in_wishlist"] is True

    # Retrieve wishlist
    get_res = client.get(
        "/api/v1/wishlist",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert get_res.status_code == 200
    data = get_res.json()
    assert data["total_items"] == 1
    assert data["items"][0]["product_id"] == product_id

    # Toggle: Remove
    remove_res = client.post(
        "/api/v1/wishlist/toggle",
        json={"product_id": product_id},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert remove_res.status_code == 200
    assert remove_res.json()["in_wishlist"] is False

    # Retrieve wishlist again (empty)
    get_empty = client.get(
        "/api/v1/wishlist",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert get_empty.json()["total_items"] == 0

def test_wishlist_move_to_cart(client):
    user_id = str(uuid.uuid4())
    token = create_access_token({"sub": user_id, "role": "customer", "email": "mover@test.com"})

    prod_res = client.get("/api/v1/products?limit=1")
    product_id = prod_res.json()["items"][0]["id"]

    # Add to wishlist
    client.post(
        "/api/v1/wishlist/toggle",
        json={"product_id": product_id},
        headers={"Authorization": f"Bearer {token}"},
    )

    # Move to cart
    move_res = client.post(
        f"/api/v1/wishlist/{product_id}/move-to-cart",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert move_res.status_code == 200
    assert move_res.json()["success"] is True

    # Check cart has item
    cart_res = client.get("/api/v1/cart", headers={"Authorization": f"Bearer {token}"})
    assert cart_res.json()["items_count"] == 1

    # Check wishlist is empty
    wish_res = client.get("/api/v1/wishlist", headers={"Authorization": f"Bearer {token}"})
    assert wish_res.json()["total_items"] == 0
