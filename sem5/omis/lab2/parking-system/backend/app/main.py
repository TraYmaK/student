import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import access, admin, auth, bookings, operator, parking
from app.api.ws import manager
from app.core.config import settings
from app.core.database import SessionLocal, init_db
from app.seed import seed
from app.services.booking_service import BookingService
from app.services.errors import ServiceError


async def _hold_worker() -> None:
    """Replaces Celery beat for the demo: releases expired 15-minute holds and
    closes paid bookings that were never used. In production this loop is a
    Celery task scheduled every minute (see docker-compose.yml)."""
    while True:
        await asyncio.sleep(30)
        try:
            db = SessionLocal()
            try:
                service = BookingService(db)
                service.expire_holds()
                service.close_no_shows()
            finally:
                db.close()
        except Exception:
            # Never let a background failure kill the application.
            pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if settings.seed_demo:
        seed()
    task = asyncio.create_task(_hold_worker())
    try:
        yield
    finally:
        task.cancel()


class MainApp:
    """Application entry point named in the base UML class diagram."""

    def __init__(self):
        self.application = FastAPI(
            title=settings.app_name,
            version="1.0.0",
            lifespan=lifespan,
        )

    def start(self) -> FastAPI:
        return self.application

    def main(self, args=None) -> FastAPI:
        """Return the configured ASGI application (entry operation in the UML)."""
        del args
        return self.start()


main_app = MainApp()
app = main_app.main()

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(ServiceError)
async def service_error_handler(request: Request, exc: ServiceError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message, "code": exc.code},
    )


@app.get("/api/health")
def health():
    return {"status": "ok", "app": settings.app_name}


for module in (auth, parking, bookings, access, operator, admin):
    app.include_router(module.router, prefix=settings.api_prefix)


@app.websocket("/ws/parking/{lot_id}")
async def parking_ws(websocket: WebSocket, lot_id: int):
    await manager.connect(lot_id, websocket)
    try:
        await websocket.send_json({"type": "connected", "lot_id": lot_id})
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await manager.disconnect(lot_id, websocket)
    except Exception:
        await manager.disconnect(lot_id, websocket)
