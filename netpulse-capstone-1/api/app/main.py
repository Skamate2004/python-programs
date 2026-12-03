from contextlib import asynccontextmanager
import re
from time import perf_counter
from uuid import uuid4

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
import structlog
from structlog.contextvars import bind_contextvars, clear_contextvars

from app.db.database import Base, engine, get_session
from app.db.models import AlertRow, DeviceRow
from app.logging_config import configure_logging
from app.routes.analytics import router as analytics_router
from app.routes.devices import alerts_router, router as devices_router
from app.services.device_service import DeviceAlreadyExistsError, DeviceNotFoundError


logger = structlog.get_logger("netpulse.requests")


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    Base.metadata.create_all(bind=engine)
    for index in AlertRow.__table__.indexes:
        index.create(bind=engine, checkfirst=True)
    yield


app = FastAPI(title="NetPulse Device API", lifespan=lifespan)
app.include_router(devices_router)
app.include_router(alerts_router)
app.include_router(analytics_router)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    clear_contextvars()
    started_at = perf_counter()
    status_code = 500
    request_id = None
    try:
        supplied_id = request.headers.get("X-Request-ID", "")
        request_id = (
            supplied_id
            if re.fullmatch(r"[A-Za-z0-9_-]{1,64}", supplied_id)
            else uuid4().hex
        )
        bind_contextvars(request_id=request_id)
        try:
            response = await call_next(request)
        except Exception as exc:
            logger.exception("request_failed", error_type=type(exc).__name__)
            raise
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        try:
            route = request.scope.get("route")
            path = getattr(route, "path", None) or request.scope.get("path", "/")
            logger.info(
                "request_completed",
                request_id=request_id,
                method=request.scope.get("method", "UNKNOWN"),
                path=path,
                status_code=status_code,
                duration_ms=(perf_counter() - started_at) * 1000,
            )
        finally:
            clear_contextvars()


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(
    request: Request, exc: DeviceAlreadyExistsError
) -> JSONResponse:
    logger.warning(
        "domain_error",
        error_type=type(exc).__name__,
        device_id=str(exc.device_id) if exc.device_id is not None else None,
    )
    return JSONResponse(
        status_code=409,
        content={"detail": str(exc) or "Device already exists"},
    )


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(
    request: Request, exc: DeviceNotFoundError
) -> JSONResponse:
    logger.warning(
        "domain_error",
        error_type=type(exc).__name__,
        device_id=str(exc.device_id) if exc.device_id is not None else None,
    )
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
