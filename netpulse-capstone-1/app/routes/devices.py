from uuid import UUID

from fastapi import APIRouter, HTTPException, status

from app.models import AlertResponse, DeviceCreate, DeviceResponse, StatusUpdate
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    device_service,
)


router = APIRouter(prefix="/devices", tags=["devices"])
alerts_router = APIRouter(tags=["alerts"])


@router.get("", response_model=list[DeviceResponse])
def list_devices() -> list[DeviceResponse]:
    return device_service.list()


@router.post("", response_model=DeviceResponse, status_code=status.HTTP_201_CREATED)
def create_device(details: DeviceCreate) -> DeviceResponse:
    try:
        return device_service.register(details)
    except DeviceAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=str(exc)
        ) from exc


@router.get("/{device_id}", response_model=DeviceResponse)
def get_device(device_id: UUID) -> DeviceResponse:
    try:
        return device_service.get(device_id)
    except DeviceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc


@router.patch("/{device_id}/status", response_model=DeviceResponse)
def update_device_status(device_id: UUID, details: StatusUpdate) -> DeviceResponse:
    try:
        return device_service.update_status(device_id, details.status)
    except DeviceNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)
        ) from exc

@alerts_router.get("/alerts", response_model=list[AlertResponse])
def list_alerts() -> list[AlertResponse]:
    return device_service.list_alerts()
