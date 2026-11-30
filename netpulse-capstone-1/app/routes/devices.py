from uuid import UUID

from fastapi import APIRouter, status

from app.models import AlertResponse, DeviceCreate, DeviceResponse, StatusUpdate
from app.services.device_service import device_service
from app.services.probe import simulate_device_probe


router = APIRouter(prefix="/devices", tags=["devices"])
alerts_router = APIRouter(tags=["alerts"])


@router.get("", response_model=list[DeviceResponse])
def list_devices() -> list[DeviceResponse]:
    return device_service.list()


@router.post("", response_model=DeviceResponse, status_code=status.HTTP_201_CREATED)
def create_device(details: DeviceCreate) -> DeviceResponse:
    return device_service.register(details)


@router.get("/summary")
def get_device_summary() -> dict[str, int | list[str]]:
    return device_service.summary()


@router.get("/{device_id}", response_model=DeviceResponse)
def get_device(device_id: UUID) -> DeviceResponse:
    return device_service.get_device(device_id)


@router.get("/{device_id}/probe")
async def probe_device(device_id: UUID) -> dict[str, str | bool]:
    device_service.get_device(device_id)
    return await simulate_device_probe(str(device_id))


@router.patch("/{device_id}/status", response_model=DeviceResponse)
def update_device_status(device_id: UUID, details: StatusUpdate) -> DeviceResponse:
    return device_service.update_status(device_id, details.status)

@alerts_router.get("/alerts", response_model=list[AlertResponse])
def list_alerts() -> list[AlertResponse]:
    return device_service.list_alerts()
