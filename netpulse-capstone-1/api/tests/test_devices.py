import asyncio
import json
import logging
import re
import sys
from datetime import datetime
from unittest.mock import patch
from uuid import UUID, uuid4

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import select
from starlette.responses import Response
from structlog.contextvars import bind_contextvars, get_contextvars

import app.main as main_module
from app.db.database import get_session
from app.db.models import AlertRow, DeviceRow
from app.main import app, request_id_middleware
from app.services.device_service import DeviceAlreadyExistsError


@pytest.fixture
def client(test_session_factory, monkeypatch) -> TestClient:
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

    app_logger = logging.getLogger("netpulse")
    monkeypatch.setattr(app_logger, "handlers", [])
    monkeypatch.setattr(app_logger, "level", app_logger.level)
    monkeypatch.setattr(app_logger, "propagate", app_logger.propagate)
    monkeypatch.setattr(main_module, "engine", test_session_factory.kw["bind"])
    app.dependency_overrides[get_session] = override_get_session
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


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


def test_registration_log_is_json_with_request_id(
    capsys, client: TestClient, monkeypatch
) -> None:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(message)s"))
    monkeypatch.setattr(logging.getLogger("netpulse"), "handlers", [handler])
    response = client.post(
        "/devices",
        headers={"X-Request-ID": "register-trace"},
        json={"name": "router", "device_type": "router", "ip_address": "192.0.2.1"},
    )

    assert response.status_code == 201
    events = [json.loads(line) for line in capsys.readouterr().err.splitlines()]
    registered = [event for event in events if event["event"] == "device.registered"]
    assert len(registered) == 1
    assert registered[0]["device_id"] == response.json()["device_id"]
    assert registered[0]["request_id"] == "register-trace"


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


def test_repeated_offline_status_patch_creates_one_alert(
    client: TestClient, test_session_factory
) -> None:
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
    with test_session_factory() as session:
        persisted_device = session.scalar(
            select(DeviceRow).where(DeviceRow.device_id == UUID(device_id))
        )
        persisted_alerts = session.scalars(
            select(AlertRow).where(AlertRow.device_id == UUID(device_id))
        ).all()
        assert persisted_device.status == "offline"
        assert len(persisted_alerts) == 1


def test_offline_transition_logs_correlated_events(
    capsys, client: TestClient, monkeypatch
) -> None:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(message)s"))
    monkeypatch.setattr(logging.getLogger("netpulse"), "handlers", [handler])
    created = client.post(
        "/devices",
        json={"name": "router", "device_type": "router", "ip_address": "192.0.2.22"},
    )
    assert created.status_code == 201
    device_id = created.json()["device_id"]
    capsys.readouterr()

    response = client.patch(
        f"/devices/{device_id}/status",
        headers={"X-Request-ID": "lab-trace-401"},
        json={"status": "offline"},
    )
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "lab-trace-401"
    events = [json.loads(line) for line in capsys.readouterr().err.splitlines()]
    assert {event["event"] for event in events} == {
        "device_status_changed", "offline_alert_created", "request_completed"
    }
    assert all(event["request_id"] == "lab-trace-401" for event in events)
    assert all(
        event["device_id"] == device_id
        for event in events
        if event["event"] in {"device_status_changed", "offline_alert_created"}
    )

    repeated = client.patch(
        f"/devices/{device_id}/status",
        headers={"X-Request-ID": "lab-trace-401"},
        json={"status": "offline"},
    )
    assert repeated.status_code == 200
    repeated_events = [json.loads(line) for line in capsys.readouterr().err.splitlines()]
    assert [event["event"] for event in repeated_events] == ["request_completed"]
    assert len(client.get("/alerts").json()) == 1


def test_failed_alert_creation_rolls_back_status(
    client: TestClient, test_session_factory
) -> None:
    created = client.post(
        "/devices",
        json={"name": "router", "device_type": "router", "ip_address": "192.0.2.21"},
    )
    assert created.status_code == 201
    device_id = UUID(created.json()["device_id"])

    with patch(
        "app.repositories.sqlalchemy_device_repository.SQLAlchemyDeviceRepository.save_alert",
        side_effect=RuntimeError("simulated alert failure"),
    ):
        with pytest.raises(RuntimeError, match="simulated alert failure"):
            client.patch(f"/devices/{device_id}/status", json={"status": "offline"})

    with test_session_factory() as session:
        persisted_device = session.scalar(
            select(DeviceRow).where(DeviceRow.device_id == device_id)
        )
        persisted_alerts = session.scalars(
            select(AlertRow).where(AlertRow.device_id == device_id)
        ).all()
        assert persisted_device.status == "online"
        assert persisted_alerts == []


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


@pytest.mark.parametrize("supplied_id", [None, "", "bad id", "x" * 65, "bad/id"])
def test_invalid_or_missing_request_id_is_replaced(client: TestClient, supplied_id) -> None:
    headers = {} if supplied_id is None else {"X-Request-ID": supplied_id}
    response = client.get("/health", headers=headers)

    assert response.status_code == 200
    assert re.fullmatch(r"[0-9a-f]{32}", response.headers["X-Request-ID"])


def test_safe_request_id_is_echoed_on_success_and_domain_error(client: TestClient) -> None:
    request_id = "Safe_Request-123"
    headers = {"X-Request-ID": request_id}

    success = client.get("/health", headers=headers)
    missing = client.get(f"/devices/{uuid4()}", headers=headers)

    assert success.status_code == 200
    assert missing.status_code == 404
    assert success.headers["X-Request-ID"] == request_id
    assert missing.headers["X-Request-ID"] == request_id


@pytest.mark.parametrize("supplied_id", [None, "safe-Request_123", "bad/id"])
def test_request_id_is_in_rendered_json_log(
    capsys, client: TestClient, monkeypatch, supplied_id
) -> None:
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(message)s"))
    monkeypatch.setattr(logging.getLogger("netpulse"), "handlers", [handler])
    headers = {} if supplied_id is None else {"X-Request-ID": supplied_id}
    response = client.get("/health?token=DEMO-DO-NOT-USE", headers=headers)

    assert response.status_code == 200
    request_id = response.headers["X-Request-ID"]
    if supplied_id == "safe-Request_123":
        assert request_id == supplied_id
    else:
        assert re.fullmatch(r"[0-9a-f]{32}", request_id)

    output = capsys.readouterr().err
    events = [json.loads(line) for line in output.splitlines() if line.startswith("{")]
    completed = [event for event in events if event.get("event") == "request_completed"]
    assert len(completed) == 1
    assert completed[0]["level"] == "info"
    assert completed[0]["request_id"] == request_id
    assert datetime.fromisoformat(completed[0]["timestamp"]).utcoffset() is not None
    assert completed[0]["path"] == "/health"
    assert "DEMO-DO-NOT-USE" not in output


@pytest.mark.parametrize("fail", [False, True])
def test_request_id_context_is_bound_and_cleared(fail: bool) -> None:
    async def exercise_middleware() -> None:
        bind_contextvars(stale="value")
        request = Request(
            {"type": "http", "headers": [(b"x-request-id", b"safe-id")]}
        )

        async def call_next(request: Request) -> Response:
            assert get_contextvars() == {"request_id": "safe-id"}
            if fail:
                raise RuntimeError("downstream failure")
            return Response()

        if fail:
            with pytest.raises(RuntimeError, match="downstream failure"):
                await request_id_middleware(request, call_next)
        else:
            response = await request_id_middleware(request, call_next)
            assert response.headers["X-Request-ID"] == "safe-id"
        assert get_contextvars() == {}

    asyncio.run(exercise_middleware())


def test_missing_device_logs_one_warning_and_one_request_completion(
    client: TestClient, caplog, monkeypatch
) -> None:
    monkeypatch.setattr(logging.getLogger("netpulse"), "propagate", True)
    caplog.set_level(logging.INFO, logger="netpulse.requests")
    device_id = uuid4()

    response = client.get(
        f"/devices/{device_id}?token=secret-value",
        headers={"X-Request-ID": "request-123"},
    )

    assert response.status_code == 404
    records = [record for record in caplog.records if record.name.startswith("netpulse")]
    warnings = [json.loads(record.getMessage()) for record in records if record.levelno == logging.WARNING]
    completed = [json.loads(record.getMessage()) for record in records if record.levelno == logging.INFO]
    assert len(warnings) == 1
    assert warnings[0]["event"] == "domain_error"
    assert warnings[0]["error_type"] == "DeviceNotFoundError"
    assert warnings[0]["device_id"] == str(device_id)
    assert len(completed) == 1
    event = completed[0]
    assert event["event"] == "request_completed"
    assert event["request_id"] == "request-123"
    assert event["method"] == "GET"
    assert event["path"] == "/devices/{device_id}"
    assert event["status_code"] == 404
    assert event["duration_ms"] >= 0
    assert "secret-value" not in json.dumps(event)


def test_duplicate_device_logs_one_warning(client: TestClient, caplog, monkeypatch) -> None:
    monkeypatch.setattr(logging.getLogger("netpulse"), "propagate", True)
    caplog.set_level(logging.INFO, logger="netpulse.requests")
    device_id = uuid4()
    with patch(
        "app.repositories.sqlalchemy_device_repository.SQLAlchemyDeviceRepository.add_device",
        side_effect=DeviceAlreadyExistsError("duplicate", device_id),
    ):
        response = client.post(
            "/devices",
            json={"name": "router", "device_type": "router", "ip_address": "192.0.2.1"},
        )

    assert response.status_code == 409
    assert response.json() == {"detail": "duplicate"}
    records = [record for record in caplog.records if record.name == "netpulse.requests"]
    warnings = [json.loads(record.getMessage()) for record in records if record.levelno == logging.WARNING]
    assert len(warnings) == 1
    assert warnings[0]["event"] == "domain_error"
    assert warnings[0]["error_type"] == "DeviceAlreadyExistsError"
    assert warnings[0]["device_id"] == str(device_id)
    assert len([record for record in records if json.loads(record.getMessage())["event"] == "request_completed"]) == 1


def test_unexpected_error_logs_traceback_and_one_500_completion(
    client: TestClient, caplog, monkeypatch
) -> None:
    monkeypatch.setattr(logging.getLogger("netpulse"), "propagate", True)
    caplog.set_level(logging.INFO, logger="netpulse.requests")
    with patch(
        "app.repositories.sqlalchemy_device_repository.SQLAlchemyDeviceRepository.get_device",
        side_effect=RuntimeError("secret-connection-url"),
    ):
        with pytest.raises(RuntimeError, match="secret-connection-url"):
            client.get(f"/devices/{uuid4()}?token=secret-query")

    records = [record for record in caplog.records if record.name == "netpulse.requests"]
    errors = [record for record in records if record.levelno == logging.ERROR]
    completed = [json.loads(record.getMessage()) for record in records if record.levelno == logging.INFO]
    assert len(errors) == 1
    error = json.loads(errors[0].getMessage())
    assert error["event"] == "request_failed"
    assert error["error_type"] == "RuntimeError"
    assert "Traceback" in error["exception"]
    assert len(completed) == 1
    assert completed[0]["event"] == "request_completed"
    assert completed[0]["status_code"] == 500
    assert "secret-query" not in json.dumps(completed[0])
    assert "secret-connection-url" not in json.dumps(completed[0])


def test_list_devices_filters_sorts_and_paginates(client: TestClient) -> None:
    devices = [
        {"name": "Cisco-Core", "device_type": "router", "ip_address": "192.0.2.31", "status": "online"},
        {"name": "Branch-Router", "device_type": "router", "ip_address": "192.0.2.32", "status": "offline"},
        {"name": "File-Server", "device_type": "server", "ip_address": "192.0.2.33", "status": "online"},
    ]
    created = [client.post("/devices", json=device).json() for device in devices]

    all_devices = client.get("/devices").json()
    ordered_ids = sorted(device["device_id"] for device in all_devices)
    assert [device["device_id"] for device in all_devices] == ordered_ids
    assert [device["device_id"] for device in client.get("/devices?offset=1&limit=1").json()] == ordered_ids[1:2]
    assert [device["name"] for device in client.get("/devices?status=offline").json()] == ["Branch-Router"]
    assert {
        device["name"]
        for device in client.get("/devices?device_type=router").json()
    } == {"Branch-Router", "Cisco-Core"}
    assert [device["name"] for device in client.get("/devices?search=cisco").json()] == ["Cisco-Core"]
    assert len(created) == 3


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1"])
def test_list_devices_rejects_invalid_pagination(client: TestClient, query: str) -> None:
    assert client.get(f"/devices?{query}").status_code == 422