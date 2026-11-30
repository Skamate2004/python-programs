from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_and_device_lifecycle() -> None:
    assert client.get("/health").json() == {"status": "ok"}

    created = client.post(
        "/devices",
        json={
            "name": "router",
            "device_type": "router",
            "ip_address": "192.0.2.1",
        },
    )
    assert created.status_code == 201
    created_device = created.json()
    assert created_device["device_type"] == "router"
    assert created_device["status"] == "online"
    device_id = created_device["device_id"]

    listed = client.get("/devices")
    assert listed.status_code == 200
    assert any(item["device_id"] == device_id for item in listed.json())
    assert client.get(f"/devices/{device_id}").status_code == 200
    updated = client.patch(
        f"/devices/{device_id}/status", json={"status": "online"}
    )
    assert updated.json()["status"] == "online"


def test_create_rejects_invalid_device_fields() -> None:
    base_payload = {
        "name": "router",
        "device_type": "router",
        "ip_address": "192.0.2.1",
    }

    invalid_ip = {**base_payload, "ip_address": "2001:db8::1"}
    invalid_type = {**base_payload, "device_type": "firewall"}
    invalid_status = {**base_payload, "status": "maintenance"}

    assert client.post("/devices", json=invalid_ip).status_code == 422
    assert client.post("/devices", json=invalid_type).status_code == 422
    assert client.post("/devices", json=invalid_status).status_code == 422