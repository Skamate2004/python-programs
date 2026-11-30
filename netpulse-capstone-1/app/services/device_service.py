from __future__ import annotations

import logging
from uuid import uuid4
from uuid import UUID

import structlog

from app.events import create_offline_alert
from app.models import AlertResponse, DeviceCreate, DeviceResponse, DeviceStatus
from app.repositories.contracts import DeviceRepository


logger = logging.getLogger("netpulse.devices")
event_logger = structlog.get_logger("netpulse.devices")


class DeviceAlreadyExistsError(Exception):
    def __init__(self, message: str, device_id: UUID | None = None) -> None:
        super().__init__(message)
        self.device_id = device_id


class DeviceNotFoundError(Exception):
    def __init__(self, message: str, device_id: UUID | None = None) -> None:
        super().__init__(message)
        self.device_id = device_id


class DeviceService:
    def __init__(self, repository: DeviceRepository) -> None:
        self._repository = repository

    def register(self, details: DeviceCreate | DeviceResponse) -> DeviceResponse:
        if isinstance(details, DeviceResponse):
            device = details.model_copy(deep=True)
        else:
            device = DeviceResponse(device_id=uuid4(), **details.model_dump())

        if self._repository.get_device(device.device_id) is not None:
            raise DeviceAlreadyExistsError(
                f"Device {device.device_id} is already registered", device.device_id
            )
        registered = self._repository.add_device(device)
        logger.info("device.registered device_id=%s", registered.device_id)
        return registered

    def list(self) -> list[DeviceResponse]:
        return self._repository.list_devices()

    def summary(self) -> dict[str, int | list[str]]:
        devices = self.list()
        return {
            "total_devices": len(devices),
            "online_devices": sum(device.status == "online" for device in devices),
            "offline_devices": sum(device.status == "offline" for device in devices),
            "device_types": sorted({device.device_type for device in devices}),
        }

    def get_device(self, device_id: UUID) -> DeviceResponse:
        device = self._repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(f"Device {device_id} was not found", device_id)
        return device

    def get(self, device_id: UUID) -> DeviceResponse:
        return self.get_device(device_id)

    def list_alerts(self) -> list[AlertResponse]:
        return self._repository.list_alerts()

    def update_status(
        self, device_id: UUID, new_status: DeviceStatus
    ) -> DeviceResponse:
        current_device = self.get_device(device_id)
        updated_device = self._repository.update_status(device_id, new_status)
        if updated_device is None:
            raise DeviceNotFoundError(f"Device {device_id} was not found", device_id)

        if current_device.status == "online" and new_status == "offline":
            create_offline_alert(self._repository, device_id)
        if current_device.status != new_status:
            event_logger.info(
                "device_status_changed",
                device_id=str(device_id),
                previous_status=current_device.status,
                status=new_status,
            )
        return updated_device

    def delete(self, device_id: UUID) -> None:
        if not self._repository.delete_device(device_id):
            raise DeviceNotFoundError(f"Device {device_id} was not found", device_id)
