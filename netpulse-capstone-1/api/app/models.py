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


class DeviceEvent(BaseModel):
    event_type: str
    device_id: UUID
    occurred_at: datetime
