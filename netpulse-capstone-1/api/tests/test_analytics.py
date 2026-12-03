from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

import app.main as main_module
from app.db.database import get_session
from app.db.models import AlertRow, DeviceRow
from app.main import app


@pytest.fixture

def analytics_client(test_session_factory, monkeypatch) -> TestClient:
    def override_get_session():
        session = test_session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    monkeypatch.setattr(main_module, "engine", test_session_factory.kw["bind"])
    app.dependency_overrides[get_session] = override_get_session
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def test_analytics_endpoint_aggregates_and_joins_alerts(
    analytics_client: TestClient, test_session_factory
) -> None:
    router_online_id = uuid4()
    router_offline_id = uuid4()
    switch_online_id = uuid4()
    server_without_alert_id = uuid4()
    with test_session_factory() as session:
        session.add_all(
            [
                DeviceRow(
                    device_id=router_online_id,
                    name="Core router",
                    device_type="router",
                    ip_address="192.0.2.1",
                    status="online",
                ),
                DeviceRow(
                    device_id=router_offline_id,
                    name="Branch router",
                    device_type="router",
                    ip_address="192.0.2.2",
                    status="offline",
                ),
                DeviceRow(
                    device_id=switch_online_id,
                    name="Office switch",
                    device_type="switch",
                    ip_address="192.0.2.3",
                    status="online",
                ),
                DeviceRow(
                    device_id=server_without_alert_id,
                    name="Quiet server",
                    device_type="server",
                    ip_address="192.0.2.4",
                    status="online",
                ),
            ]
        )
        session.add_all(
            [
                AlertRow(
                    device_id=router_online_id,
                    message="router alert one",
                    timestamp=datetime(2026, 1, 1, tzinfo=timezone.utc),
                ),
                AlertRow(
                    device_id=router_online_id,
                    message="router alert two",
                    timestamp=datetime(2026, 1, 2, tzinfo=timezone.utc),
                ),
                AlertRow(
                    device_id=switch_online_id,
                    message="switch alert",
                    timestamp=datetime(2026, 1, 3, tzinfo=timezone.utc),
                ),
            ]
        )
        session.commit()

    response = analytics_client.get(
        "/analytics/devices", headers={"X-Request-ID": "analytics-check"}
    )

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "analytics-check"
    result = response.json()
    assert (result["total_devices"], result["online_devices"], result["offline_devices"]) == (4, 3, 1)
    assert result["total_alerts"] == 3
    grouped = {item["device_type"]: item for item in result["device_types"]}
    assert grouped == {
        "router": {"device_type": "router", "total": 2, "online": 1, "offline": 1},
        "switch": {"device_type": "switch", "total": 1, "online": 1, "offline": 0},
        "server": {"device_type": "server", "total": 1, "online": 1, "offline": 0},
    }
    per_device = {item["device_id"]: item["alert_count"] for item in result["alert_counts_by_device"]}
    assert per_device[str(server_without_alert_id)] == 0
    assert len(result["alert_counts_by_device"]) == 4
    assert result["repeated_alert_devices"] == [
        {
            "device_id": str(router_online_id),
            "device_name": "Core router",
            "alert_count": 2,
        }
    ]
    assert [item["message"] for item in result["latest_alerts"]] == [
        "switch alert",
        "router alert two",
        "router alert one",
    ]


def test_analytics_endpoint_returns_zeroes_for_empty_database(
    analytics_client: TestClient,
) -> None:
    response = analytics_client.get("/analytics/devices")

    assert response.status_code == 200
    result = response.json()
    assert result["total_devices"] == 0
    assert result["online_devices"] == 0
    assert result["offline_devices"] == 0
    assert result["total_alerts"] == 0
    assert result["alert_counts_by_device"] == []
    assert result["repeated_alert_devices"] == []
    assert result["latest_alerts"] == []
    assert [item["device_type"] for item in result["device_types"]] == [
        "router",
        "switch",
        "server",
    ]
    assert all(item["total"] == 0 for item in result["device_types"])
