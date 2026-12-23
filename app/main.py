import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes.auth import router as auth_router
from app.api.routes.commerce import router as commerce_router
from app.api.routes.health import router as health_router
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.mcp.server import router as mcp_router
from app.workers.order_simulator import advance_orders_once


async def _order_simulator_loop(interval_seconds: int) -> None:
    while True:
        await asyncio.sleep(interval_seconds)
        db = SessionLocal()
        try:
            advance_orders_once(db)
        except Exception:
            pass
        finally:
            db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    task = None
    if settings.ORDER_SIMULATOR_ENABLED:
        task = asyncio.create_task(_order_simulator_loop(settings.ORDER_SIMULATOR_INTERVAL))
    try:
        yield
    finally:
        if task is not None:
            task.cancel()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    application = FastAPI(
        title=settings.APP_NAME,
        debug=settings.DEBUG,
        lifespan=lifespan,
    )
    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(commerce_router)
    application.include_router(mcp_router)
    return application


app = create_app()
