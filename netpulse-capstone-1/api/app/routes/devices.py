from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from app.db.dependencies import get_device_service
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatus,
    DeviceType,
    StatusUpdate,
)
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe


router = APIRouter(prefix="/devices", tags=["devices"])
alerts_router = APIRouter(tags=["alerts"])


@router.get("", response_model=list[DeviceResponse])
def list_devices(
    status_filter: DeviceStatus | None = Query(default=None, alias="status"),
    device_type: DeviceType | None = None,
    search: str | None = None,
    limit: int | None = Query(default=None, ge=1, le=100),
    offset: int | None = Query(default=None, ge=0),
    service: DeviceService = Depends(get_device_service),
) -> list[DeviceResponse]:
    return service.list(
        status=status_filter,
        device_type=device_type,
        search=search,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=DeviceResponse, status_code=status.HTTP_201_CREATED)
def create_device(
    details: DeviceCreate,
    service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
    return service.register(details)


@router.get("/summary")
def get_device_summary(
    service: DeviceService = Depends(get_device_service),
) -> dict[str, int | list[str]]:
    return service.summary()


@router.get("/{device_id}", response_model=DeviceResponse)
def get_device(
    device_id: UUID,
    service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
    return service.get_device(device_id)


@router.get("/{device_id}/probe")
async def probe_device(
    device_id: UUID,
    service: DeviceService = Depends(get_device_service),
) -> dict[str, str | bool]:
    service.get_device(device_id)
    return await simulate_device_probe(str(device_id))


@router.patch("/{device_id}/status", response_model=DeviceResponse)
def update_device_status(
    device_id: UUID,
    details: StatusUpdate,
    service: DeviceService = Depends(get_device_service),
) -> DeviceResponse:
    return service.update_status(device_id, details.status)

@alerts_router.get("/alerts", response_model=list[AlertResponse])
def list_alerts(
    service: DeviceService = Depends(get_device_service),
) -> list[AlertResponse]:
    return service.list_alerts()
