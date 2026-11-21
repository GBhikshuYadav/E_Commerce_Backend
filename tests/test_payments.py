def test_simulate_payment(client):
    payload = {
        "amount": 1000.0,
        "method": "UPI",
        "pincode": "560001"
    }
    response = client.post("/api/v1/payments/simulate", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert "order_id" in data
    assert "transaction_id" in data
    assert data["amount"] == 1000.0
    assert data["base_amount"] > 0
    assert data["gst_amount"] > 0
    assert round(data["base_amount"] + data["gst_amount"], 2) == 1000.0

