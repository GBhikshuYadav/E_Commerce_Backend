def test_valid_metro_pincode(client):
    response = client.get("/api/v1/pincode/560001")
    assert response.status_code == 200
    data = response.json()
    assert data["deliverable"] is True
    assert data["city"] == "Bengaluru"
    assert data["state"] == "Karnataka"
    assert data["cod_available"] is True

def test_generic_pincode(client):
    response = client.get("/api/v1/pincode/123456")
    assert response.status_code == 200
    data = response.json()
    assert data["deliverable"] is True
    assert data["pincode"] == "123456"

def test_invalid_pincode(client):
    response = client.get("/api/v1/pincode/abc")
    assert response.status_code == 400

