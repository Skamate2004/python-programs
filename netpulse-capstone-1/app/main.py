from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from app.db.database import Base, engine, get_session
from app.db.models import AlertRow, DeviceRow
from app.routes.devices import alerts_router, router as devices_router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="NetPulse Device API", lifespan=lifespan)
app.include_router(devices_router)
app.include_router(alerts_router)


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(
    request: Request, exc: DeviceAlreadyExistsError
) -> JSONResponse:
    return JSONResponse(
        status_code=409,
        content={"detail": str(exc) or "Device already exists"},
    )


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(
    request: Request, exc: DeviceNotFoundError
) -> JSONResponse:
    return JSONResponse(
        status_code=404,
        content={"detail": str(exc) or "Device not found"},
    )


@app.get(
    "/health",
    tags=["health"],
    dependencies=[Depends(get_session, scope="function")],
)
def health_check() -> dict[str, str]:
    return {"status": "ok"}
