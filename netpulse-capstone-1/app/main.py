from fastapi import FastAPI

from app.routes.devices import alerts_router, router as devices_router


app = FastAPI(title="NetPulse Device API")
app.include_router(devices_router)
app.include_router(alerts_router)


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}
