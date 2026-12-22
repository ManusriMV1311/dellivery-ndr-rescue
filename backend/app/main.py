
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import settings
from app.core.logging import configure_logging, get_logger

configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Application starting")
    yield
    logger.info("Application shutting down")


app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered Non-Delivery Report resolution platform",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)


@app.get("/health")
def health_check() -> dict[str, str]:
    logger.info("Health check requested")

    return {
        "status": "healthy",
        "service": "dellivery-ndr-rescue",
        "environment": settings.ENVIRONMENT,
    }
