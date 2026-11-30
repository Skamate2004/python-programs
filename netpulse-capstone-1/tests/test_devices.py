from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

import app.db.database as database
from app.main import app
from app.services.device_service import DeviceAlreadyExistsError


@pytest.fixture
def client(test_session_factory, monkeypatch) -> TestClient:
    monkeypatch.setattr(database, "SessionLocal", test_session_factory)
    test_client = TestClient(app)
    try:
        yield test_client
    finally:
        test_client.close()


def test_health_and_device_lifecycle(client: TestClient) -> None:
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


def test_device_summary_route(client: TestClient) -> None:
    response = client.get("/devices/summary")

    assert response.status_code == 200
    assert set(response.json()) == {
        "total_devices",
        "online_devices",
        "offline_devices",
        "device_types",
    }
    assert response.json()["device_types"] == sorted(set(response.json()["device_types"]))


def test_repeated_offline_status_patch_creates_one_alert(client: TestClient) -> None:
    created = client.post(
        "/devices",
        json={
            "name": "alert-router",
            "device_type": "router",
            "ip_address": "192.0.2.20",
        },
    )
    assert created.status_code == 201
    device_id = created.json()["device_id"]

    first_update = client.patch(
        f"/devices/{device_id}/status", json={"status": "offline"}
    )
    second_update = client.patch(
        f"/devices/{device_id}/status", json={"status": "offline"}
    )
    assert first_update.status_code == second_update.status_code == 200

    alerts = client.get("/alerts").json()
    assert sum(alert["device_id"] == device_id for alert in alerts) == 1


def test_create_rejects_invalid_device_fields(client: TestClient) -> None:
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


def test_domain_errors_use_app_level_handlers(client: TestClient) -> None:
    with patch(
        "app.repositories.sqlalchemy_device_repository.SQLAlchemyDeviceRepository.add_device",
        side_effect=DeviceAlreadyExistsError("Device already exists"),
    ):
        conflict = client.post(
            "/devices",
            json={
                "name": "router",
                "device_type": "router",
                "ip_address": "192.0.2.1",
            },
        )

    assert conflict.status_code == 409
    assert conflict.json() == {"detail": "Device already exists"}

    missing = client.get(f"/devices/{uuid4()}")
    assert missing.status_code == 404
    assert missing.json()["detail"].endswith("was not found")

    invalid = client.post("/devices", json={"name": "incomplete"})
    assert invalid.status_code == 422


def test_probe_is_simulated_and_has_no_device_or_alert_side_effects(
    client: TestClient,
) -> None:
    alerts_before = client.get("/alerts").json()
    created = client.post(
        "/devices",
        json={
            "name": "probe-router",
            "device_type": "router",
            "ip_address": "192.0.2.10",
        },
    )
    device_id = created.json()["device_id"]

    probe = client.get(f"/devices/{device_id}/probe")
    assert probe.status_code == 200
    assert probe.json() == {
        "device_id": device_id,
        "reachable": True,
        "simulated": True,
    }
    assert client.get(f"/devices/{device_id}").json()["status"] == "online"
    assert client.get("/alerts").json() == alerts_before


def test_probe_returns_domain_404_for_missing_device(client: TestClient) -> None:
    response = client.get(f"/devices/{uuid4()}/probe")

    assert response.status_code == 404
    assert response.json()["detail"].endswith("was not found")