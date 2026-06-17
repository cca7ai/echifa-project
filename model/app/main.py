"""
E-Chifa ML Service — Main Application Entry Point.

This service handles the AI/ML pipeline for identity verification:
- Image preprocessing
- Face detection
- Document classification
- OCR + NER (information extraction)
- Face matching
- Identity verification & confidence scoring
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from loguru import logger

from app.api.routes import verification, health, config
from app.config import settings
from app.models.registry import ModelRegistry


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manage application startup and shutdown.

    On startup: load all ML models into memory once.
    On shutdown: release resources gracefully.

    Why lifespan instead of @app.on_event?
    - on_event is deprecated in FastAPI >= 0.109
    - lifespan gives us a clean context manager pattern
    """
    logger.info("Starting E-Chifa ML Service...")
    logger.info(f"Environment: {settings.ENV}")
    logger.info(f"Weights path: {settings.MODEL_WEIGHTS_PATH}")

    # Load all ML models at startup (expensive, do it once)
    registry = ModelRegistry()
    await registry.load_all()
    app.state.model_registry = registry

    logger.info("All models loaded successfully. Service is ready.")
    yield

    # Cleanup on shutdown
    logger.info("Shutting down ML Service...")
    del app.state.model_registry


app = FastAPI(
    title="E-Chifa ML Service",
    description="Service d'intelligence artificielle pour la vérification d'identité",
    version="1.0.0",
    lifespan=lifespan,
)

# --- Register Routes ---
app.include_router(health.router, tags=["Health"])
app.include_router(verification.router, prefix="/api/v1", tags=["Verification"])
app.include_router(config.router, prefix="/api/v1", tags=["Configuration"])


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
