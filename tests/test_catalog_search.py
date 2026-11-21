import uuid
import pytest
from app.core.security import create_access_token

def test_list_products_pagination(client):
    """Catalog endpoint returns paginated product summaries."""
    response = client.get("/api/v1/products?page=1&limit=4")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert len(data["items"]) <= 4
    assert data["page"] == 1
    assert data["limit"] == 4

def test_search_keyword(client):
    """Keyword search returns matching items in title or description."""
    # Search for iPhone
    res_iphone = client.get("/api/v1/products?q=iPhone")
    assert res_iphone.status_code == 200
    items = res_iphone.json()["items"]
    assert len(items) >= 1
    assert any("iPhone" in item["title"] for item in items)

    # Search for Sony
    res_sony = client.get("/api/v1/products?q=Sony")
    assert res_sony.status_code == 200
    items_sony = res_sony.json()["items"]
    assert len(items_sony) >= 1
    assert any("Sony" in item["title"] for item in items_sony)

def test_category_filter(client):
    """Filter by category_slug only returns products in that category."""
    response = client.get("/api/v1/products?category_slug=mobiles")
    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) >= 2
    for item in items:
        assert item["category_name"] == "Mobiles"

def test_price_sorting(client):
    """Sorting by price_asc and price_desc correctly orders products."""
    res_asc = client.get("/api/v1/products?sort_by=price_asc")
    assert res_asc.status_code == 200
    prices_asc = [p["selling_price"] for p in res_asc.json()["items"]]
    assert prices_asc == sorted(prices_asc)

    res_desc = client.get("/api/v1/products?sort_by=price_desc")
    assert res_desc.status_code == 200
    prices_desc = [p["selling_price"] for p in res_desc.json()["items"]]
    assert prices_desc == sorted(prices_desc, reverse=True)

def test_get_product_detail_by_slug(client):
    """Retrieves full PDP information including variants, images, breadcrumbs, and specifications."""
    slug = "apple-iphone-15-pro-128gb-natural-titanium"
    response = client.get(f"/api/v1/products/{slug}")
    assert response.status_code == 200
    pdp = response.json()
    assert pdp["slug"] == slug
    assert "Apple" in pdp["title"]
    assert len(pdp["variants"]) >= 2
    assert len(pdp["images"]) >= 1
    assert len(pdp["breadcrumbs"]) >= 3
    assert pdp["brand"]["name"] == "Apple"
    assert "A17 Pro" in str(pdp["specifications"])

def test_product_detail_not_found_returns_404(client):
    """Non-existent product slug returns HTTP 404."""
    response = client.get("/api/v1/products/non-existent-product-12345")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()

def test_categories_hierarchy(client):
    """Returns active categories tree."""
    response = client.get("/api/v1/categories")
    assert response.status_code == 200
    categories = response.json()
    assert len(categories) >= 14
    slugs = [c["slug"] for c in categories]
    assert "mobiles" in slugs
    assert "electronics" in slugs

def test_search_suggestions(client):
    """Autocomplete suggestions return matching prefixes."""
    # Prefix search
    res = client.get("/api/v1/search/suggestions?q=iph")
    assert res.status_code == 200
    sugg = res.json()["suggestions"]
    assert any("iPhone" in s for s in sugg)

    # Empty query returns trending searches
    res_empty = client.get("/api/v1/search/suggestions")
    assert res_empty.status_code == 200
    assert len(res_empty.json()["suggestions"]) >= 4

def test_vendor_media_upload_permissions(client):
    """Customer is denied upload URL; Vendor is authorized."""
    # 1. Customer token
    cust_token = create_access_token({"sub": str(uuid.uuid4()), "user_metadata": {"role": "customer"}})
    cust_res = client.post(
        "/api/v1/vendor/media/upload-url",
        json={"file_name": "product_photo.jpg"},
        headers={"Authorization": f"Bearer {cust_token}"}
    )
    assert cust_res.status_code == 403

    # 2. Vendor token
    vendor_token = create_access_token({"sub": str(uuid.uuid4()), "user_metadata": {"role": "vendor"}})
    vendor_res = client.post(
        "/api/v1/vendor/media/upload-url",
        json={"file_name": "product_photo.webp"},
        headers={"Authorization": f"Bearer {vendor_token}"}
    )
    assert vendor_res.status_code == 200
    data = vendor_res.json()
    assert data["bucket"] == "product-media"
    assert data["file_path"].endswith(".webp")
    assert "storage/v1/object/public/product-media" in data["public_url"]

def test_vendor_create_product_and_variant(client):
    """Vendor can create a product and allocate SKU variant inventory."""
    vendor_token = create_access_token({"sub": str(uuid.uuid4()), "user_metadata": {"role": "vendor"}})
    headers = {"Authorization": f"Bearer {vendor_token}"}

    # 1. Create product
    new_product_payload = {
        "title": "OnePlus 12 5G (Flowy Emerald, 16GB RAM, 512GB Storage)",
        "category_id": 1,
        "description": "Snapdragon 8 Gen 3 Mobile Platform with 4th Gen Hasselblad Camera.",
        "specifications": {"RAM": "16 GB", "Storage": "512 GB", "Battery": "5400 mAh"}
    }
    prod_res = client.post("/api/v1/vendor/products", json=new_product_payload, headers=headers)
    assert prod_res.status_code == 201
    prod_data = prod_res.json()
    p_id = prod_data["id"]

    # 2. Add Variant with Inventory
    variant_payload = {
        "sku": f"OP12-EMERALD-{uuid.uuid4().hex[:4]}",
        "variant_attributes": {"color": "Flowy Emerald", "storage": "512 GB"},
        "mrp": 69999.0,
        "selling_price": 64999.0,
        "initial_quantity": 20
    }
    var_res = client.post(f"/api/v1/vendor/products/{p_id}/variants", json=variant_payload, headers=headers)
    assert var_res.status_code == 201
    assert var_res.json()["available_quantity"] == 20

