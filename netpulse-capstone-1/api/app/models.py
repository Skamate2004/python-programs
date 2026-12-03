import ipaddress
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


DeviceType = Literal["router", "switch", "server"]
DeviceStatus = Literal["online", "offline"]


class DeviceFields(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    device_type: DeviceType
    ip_address: str
    status: DeviceStatus = "online"

    @field_validator("ip_address")
    @classmethod
    def validate_ipv4(cls, value: str) -> str:
        try:
            address = ipaddress.ip_address(value)
        except ValueError as exc:
            raise ValueError("ip_address must be a valid IPv4 address") from exc

        if address.version != 4:
            raise ValueError("ip_address must be a valid IPv4 address")
        return str(address)


class DeviceCreate(DeviceFields):
    pass


class DeviceResponse(DeviceFields):
    device_id: UUID


class StatusUpdate(BaseModel):
    status: DeviceStatus


class AlertResponse(BaseModel):
    device_id: UUID
    message: str
    timestamp: datetime


class DeviceTypeAnalytics(BaseModel):
    device_type: DeviceType
    total: int
    online: int
    offline: int


class DeviceAlertCount(BaseModel):
    device_id: UUID
    device_name: str
    alert_count: int


class LatestAlertAnalytics(BaseModel):
    id: int
    device_id: UUID
    device_name: str
    message: str
    timestamp: datetime


class DeviceAnalyticsResponse(BaseModel):
    total_devices: int
    online_devices: int
    offline_devices: int
    device_types: list[DeviceTypeAnalytics]
    total_alerts: int
    alert_counts_by_device: list[DeviceAlertCount]
    repeated_alert_devices: list[DeviceAlertCount]
    latest_alerts: list[LatestAlertAnalytics]


class DeviceEvent(BaseModel):
    event_type: str
    device_id: UUID
    occurred_at: datetime
