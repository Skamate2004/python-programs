from datetime import datetime, timezone

from app.models import AlertResponse, DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository


def test_repository_storage_is_instance_scoped_and_returns_copies() -> None:
    repository = InMemoryDeviceRepository()
    details = DeviceCreate(
        name="router",
        device_type="router",
        ip_address="192.0.2.1",
    )
    device = repository.add_device(details)

    device.name = "changed"
    listed_devices = repository.list_devices()
    assert listed_devices[0].name == "router"
    listed_devices[0].name = "also changed"
    assert repository.get_device(device.device_id).name == "router"

    updated = repository.update_status(device.device_id, "offline")
    assert updated is not None
    assert updated.status == "offline"

    alert = AlertResponse(
        device_id=device.device_id,
        message="Device is offline",
        timestamp=datetime.now(timezone.utc),
    )
    saved_alert = repository.save_alert(alert)
    saved_alert.message = "changed"
    listed_alerts = repository.list_alerts()
    assert listed_alerts[0].message == "Device is offline"
    listed_alerts[0].message = "also changed"
    assert repository.list_alerts()[0].message == "Device is offline"

    restarted_repository = InMemoryDeviceRepository()
    assert restarted_repository.list_devices() == []
    assert restarted_repository.list_alerts() == []
