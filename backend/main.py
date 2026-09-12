import logging
from contextlib import asynccontextmanager

from arq import create_pool
from arq.connections import RedisSettings
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.config import get_settings
from app.core.app_logging import setup_logging
from app.core.exception_handlers import register_exception_handlers
from app.core.maintenance_middleware import MaintenanceMiddleware

settings = get_settings()
setup_logging(settings)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    arq_pool = await create_pool(
        RedisSettings.from_dsn(settings.redis_url),
        default_queue_name=settings.arq_queue_name,
    )
    app.state.arq = arq_pool
    logger.info("Arq Redis pool connected")
    try:
        yield
    finally:
        await arq_pool.aclose()
        logger.info("Arq Redis pool closed")


app = FastAPI(title=settings.app_name, version=settings.app_version, lifespan=lifespan)
# Registered before CORS on purpose — Starlette runs the last-added middleware outermost,
# so CORS must wrap the error capture for 500 responses to keep their CORS headers.
register_exception_handlers(app)
app.add_middleware(MaintenanceMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api")
logger.info(
    "FastAPI app initialized: name=%s version=%s",
    settings.app_name,
    settings.app_version,
)


@app.get("/health")
async def health(request: Request) -> dict:
    try:
        await request.app.state.arq.ping()
        return {"status": "ok", "redis": "ok"}
    except Exception:
        logger.warning("Redis health check failed")
        return {"status": "degraded", "redis": "error"}
