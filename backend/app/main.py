from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.eval import router as eval_router
from app.api.ops import router as ops_router
from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.services.conversation_repository import (
    InMemoryConversationRepository,
)

configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Application starting")

    app.state.conversation_repository = InMemoryConversationRepository()
    app.state.conversation_api_keys = {}

    yield

    app.state.conversation_api_keys.clear()
    logger.info("Application shutting down")


app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered Non-Delivery Report resolution platform",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.include_router(eval_router)
app.include_router(ops_router)


@app.get("/health")
def health_check() -> dict[str, str]:
    logger.info("Health check requested")

    return {
        "status": "healthy",
        "service": "dellivery-ndr-rescue",
        "environment": settings.ENVIRONMENT,
    }
