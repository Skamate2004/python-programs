from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING
from uuid import UUID

import structlog

from app.models import AlertResponse, DeviceEvent

if TYPE_CHECKING:
    from app.repositories.contracts import DeviceRepository


class EventBus:
    def __init__(self) -> None:
        self._events: list[DeviceEvent] = []

    def publish(self, event_type: str, device_id: UUID) -> None:
        self._events.append(
            DeviceEvent(
                event_type=event_type,
                device_id=device_id,
                occurred_at=datetime.now(timezone.utc),
            )
        )

    def history(self) -> list[DeviceEvent]:
        return list(self._events)


event_bus = EventBus()


def create_offline_alert(
    repository: DeviceRepository, device_id: UUID
) -> None:
    repository.save_alert(
        AlertResponse(
            device_id=device_id,
            message=f"Device {device_id} went offline",
            timestamp=datetime.now(timezone.utc),
        )
    )
    structlog.get_logger("netpulse.events").info(
        "offline_alert_created", device_id=str(device_id)
    )
