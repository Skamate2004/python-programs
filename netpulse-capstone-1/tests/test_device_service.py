import pytest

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