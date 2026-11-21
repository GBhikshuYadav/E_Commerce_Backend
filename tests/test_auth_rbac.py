import uuid
from datetime import timedelta
import pytest
from app.core.security import create_access_token

def test_missing_token_returns_401(client):
    """Endpoints requiring authentication must return 401 when no token is provided."""
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert "Authentication credentials were not provided" in response.json()["detail"]

def test_expired_token_returns_401(client):
    """Expired tokens must be rejected with 401."""
    expired_token = create_access_token(
        {"sub": str(uuid.uuid4()), "phone": "+919876543210"},
        expires_delta=timedelta(seconds=-60)
    )
    headers = {"Authorization": f"Bearer {expired_token}"}
    response = client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 401
    assert "expired" in response.json()["detail"].lower()

def test_invalid_signature_token_returns_401(client):
    """Tokens with an invalid signature must return 401."""
    import jwt
    fake_token = jwt.encode({"sub": str(uuid.uuid4())}, "wrong_secret_key", algorithm="HS256")
    headers = {"Authorization": f"Bearer {fake_token}"}
    response = client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 401
    assert "Invalid authentication credentials" in response.json()["detail"]

def test_valid_token_resolves_profile(client):
    """A valid JWT resolves user details and defaults to 'customer' role."""
    user_id = str(uuid.uuid4())
    token = create_access_token({
        "sub": user_id,
        "phone": "+919876543210",
        "email": "testuser@shopsphere.in"
    })
    headers = {"Authorization": f"Bearer {token}"}
    response = client.get("/api/v1/auth/me", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["user_id"] == user_id
    assert data["phone"] == "+919876543210"
    assert "customer" in data["roles"]

def test_customer_denied_admin_endpoint(client):
    """A user with only customer role must receive 403 when requesting admin endpoints."""
    user_id = str(uuid.uuid4())
    token = create_access_token({
        "sub": user_id,
        "user_metadata": {"role": "customer"}
    })
    headers = {"Authorization": f"Bearer {token}"}
    response = client.get("/api/v1/auth/admin/dashboard-check", headers=headers)
    assert response.status_code == 403
    assert "requires admin privileges" in response.json()["detail"]

def test_customer_denied_vendor_endpoint(client):
    """A user with only customer role must receive 403 when requesting vendor endpoints."""
    user_id = str(uuid.uuid4())
    token = create_access_token({
        "sub": user_id,
        "user_metadata": {"role": "customer"}
    })
    headers = {"Authorization": f"Bearer {token}"}
    response = client.get("/api/v1/auth/vendor/dashboard-check", headers=headers)
    assert response.status_code == 403
    assert "requires vendor privileges" in response.json()["detail"]

def test_vendor_access_vendor_endpoint(client):
    """A user with vendor privileges can access vendor dashboard check."""
    user_id = str(uuid.uuid4())
    token = create_access_token({
        "sub": user_id,
        "user_metadata": {"role": "vendor"}
    })
    headers = {"Authorization": f"Bearer {token}"}
    response = client.get("/api/v1/auth/vendor/dashboard-check", headers=headers)
    assert response.status_code == 200
    assert response.json()["status"] == "authorized"
    assert response.json()["role"] == "vendor"

def test_admin_has_universal_privileges(client):
    """Admin users pass both admin and vendor gatekeepers."""
    admin_id = str(uuid.uuid4())
    token = create_access_token({
        "sub": admin_id,
        "user_metadata": {"role": "admin"}
    })
    headers = {"Authorization": f"Bearer {token}"}
    
    # Check admin dashboard access
    res_admin = client.get("/api/v1/auth/admin/dashboard-check", headers=headers)
    assert res_admin.status_code == 200

    # Check vendor dashboard access as admin
    res_vendor = client.get("/api/v1/auth/vendor/dashboard-check", headers=headers)
    assert res_vendor.status_code == 200

def test_sync_profile_endpoint(client):
    """Sync profile updates/provisions profile metadata."""
    user_id = str(uuid.uuid4())
    token = create_access_token({
        "sub": user_id,
        "phone": "+919876543210"
    })
    headers = {"Authorization": f"Bearer {token}"}
    payload = {
        "full_name": "Aarav Sharma",
        "avatar_url": "https://api.dicebear.com/7.x/bottts/svg?seed=Aarav",
        "email": "aarav.sharma@example.com"
    }
    response = client.post("/api/v1/auth/sync-profile", json=payload, headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "Profile synchronized successfully"
    assert data["user"]["full_name"] == "Aarav Sharma"
    assert data["user"]["email"] == "aarav.sharma@example.com"

def test_customer_address_validation_and_crud(client):
    """Tests address creation, 6-digit PIN validation, default toggling, and deletion."""
    user_id = str(uuid.uuid4())
    token = create_access_token({
        "sub": user_id,
        "phone": "+919876543210"
    })
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Invalid PIN code rejected (e.g., 5 digits or letters)
    invalid_addr = {
        "recipient_name": "Priya Patel",
        "phone": "9876543210",
        "house_flat": "Flat 402, Lotus Towers",
        "street_area": "MG Road",
        "city": "Bengaluru",
        "state": "Karnataka",
        "pin_code": "5600" # invalid: 4 digits
    }
    bad_res = client.post("/api/v1/customers/me/addresses", json=invalid_addr, headers=headers)
    assert bad_res.status_code == 422

    # 2. Valid address creation
    valid_addr_1 = {
        "recipient_name": "Priya Patel",
        "phone": "9876543210",
        "house_flat": "Flat 402, Lotus Towers",
        "street_area": "MG Road",
        "landmark": "Near Metro Station",
        "city": "Bengaluru",
        "state": "Karnataka",
        "pin_code": "560001",
        "address_type": "HOME",
        "is_default": True
    }
    res_1 = client.post("/api/v1/customers/me/addresses", json=valid_addr_1, headers=headers)
    assert res_1.status_code == 201
    addr_1_data = res_1.json()
    addr_1_id = addr_1_data["id"]
    assert addr_1_data["pin_code"] == "560001"
    assert addr_1_data["is_default"] is True

    # 3. Add second address as default -> first address should no longer be default
    valid_addr_2 = {
        "recipient_name": "Priya Work",
        "phone": "9876543210",
        "house_flat": "Tech Park Floor 3",
        "street_area": "Whitefield",
        "city": "Bengaluru",
        "state": "Karnataka",
        "pin_code": "560066",
        "address_type": "WORK",
        "is_default": True
    }
    res_2 = client.post("/api/v1/customers/me/addresses", json=valid_addr_2, headers=headers)
    assert res_2.status_code == 201
    addr_2_id = res_2.json()["id"]

    # 4. List addresses
    list_res = client.get("/api/v1/customers/me/addresses", headers=headers)
    assert list_res.status_code == 200
    addresses = list_res.json()
    assert len(addresses) >= 2
    # Ensure addr_2 is default and first in list
    assert addresses[0]["id"] == addr_2_id
    assert addresses[0]["is_default"] is True

    # 5. Patch address 1 back to default
    patch_res = client.patch(f"/api/v1/customers/me/addresses/{addr_1_id}", json={"is_default": True}, headers=headers)
    assert patch_res.status_code == 200
    assert patch_res.json()["is_default"] is True

    # 6. Delete address 2
    del_res = client.delete(f"/api/v1/customers/me/addresses/{addr_2_id}", headers=headers)
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "success"

