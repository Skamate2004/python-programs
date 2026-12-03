import json
import logging

import pytest

from app.logging_config import configure_logging
from app.models import DeviceCreate, DeviceResponse
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)
from uuid import uuid4


def test_offline_alert_hook_runs_only_on_online_to_offline_transition() -> None:
    repository = InMemoryDeviceRepository()
    service = DeviceService(repository)
    offline_device = service.register(
        DeviceCreate(
            name="offline-router",
            device_type="router",
            ip_address="192.0.2.2",
            status="offline",
        )
    )
    device = service.register(
        DeviceCreate(
            name="router",
            device_type="router",
            ip_address="192.0.2.1",
        )
    )

    service.update_status(offline_device.device_id, "offline")
    assert service.list_alerts() == []

    service.update_status(device.device_id, "offline")
    service.update_status(device.device_id, "offline")

    alerts = service.list_alerts()
    assert len(alerts) == 1
    assert alerts[0].device_id == device.device_id
    assert alerts[0].message == f"Device {device.device_id} went offline"
    assert alerts[0].timestamp.utcoffset().total_seconds() == 0

    service.update_status(device.device_id, "online")
    service.update_status(device.device_id, "offline")
    assert len(service.list_alerts()) == 2


def test_register_rejects_duplicate_ids_and_get_update_reject_missing_ids() -> None:
    service = DeviceService(InMemoryDeviceRepository())
    device = DeviceResponse(
        device_id=uuid4(),
        name="router",
        device_type="router",
        ip_address="192.0.2.1",
    )
    service.register(device)

    with pytest.raises(DeviceAlreadyExistsError):
        service.register(device)

    missing_id = uuid4()
    with pytest.raises(DeviceNotFoundError):
        service.get(missing_id)
    with pytest.raises(DeviceNotFoundError):
        service.update_status(missing_id, "offline")


def test_summary_for_empty_and_populated_repository() -> None:
    service = DeviceService(InMemoryDeviceRepository())
    assert service.summary() == {
        "total_devices": 0,
        "online_devices": 0,
        "offline_devices": 0,
        "device_types": [],
    }

    service.register(
        DeviceCreate(name="router-a", device_type="router", ip_address="192.0.2.1")
    )
    service.register(
        DeviceCreate(
            name="server-a",
            device_type="server",
            ip_address="192.0.2.2",
            status="offline",
        )
    )
    service.register(
        DeviceCreate(name="router-b", device_type="router", ip_address="192.0.2.3")
    )

    assert service.summary() == {
        "total_devices": 3,
        "online_devices": 2,
        "offline_devices": 1,
        "device_types": ["router", "server"],
    }


def test_device_logging_contains_only_event_and_device_id(caplog, monkeypatch) -> None:
    configure_logging()
    monkeypatch.setattr(logging.getLogger("netpulse"), "propagate", True)
    caplog.set_level(logging.INFO, logger="netpulse.devices")
    service = DeviceService(InMemoryDeviceRepository())
    device = service.register(
        DeviceCreate(
            name="sensitive-device-name",
            device_type="router",
            ip_address="192.0.2.1",
        )
    )
    missing_id = uuid4()
    with pytest.raises(DeviceNotFoundError):
        service.get_device(missing_id)

    records = [record for record in caplog.records if record.name == "netpulse.devices"]
    assert len(records) == 1
    assert records[0].levelno == logging.INFO
    event = json.loads(records[0].getMessage())
    assert event["event"] == "device.registered"
    assert event["device_id"] == str(device.device_id)
    assert "sensitive-device-name" not in records[0].getMessage()


def test_logging_configuration_is_idempotent_and_preserves_uvicorn(monkeypatch) -> None:
    app_logger = logging.getLogger("netpulse")
    uvicorn_logger = logging.getLogger("uvicorn")
    uvicorn_handlers = list(uvicorn_logger.handlers)
    monkeypatch.setattr(app_logger, "handlers", [])
    monkeypatch.setattr(app_logger, "level", app_logger.level)
    monkeypatch.setattr(app_logger, "propagate", app_logger.propagate)

    configure_logging()
    handlers = list(app_logger.handlers)
    configure_logging()

    assert app_logger.level == logging.INFO
    assert len(handlers) == 1
    assert app_logger.handlers == handlers
    assert uvicorn_logger.handlers == uvicorn_handlers
    handlers[0].close()