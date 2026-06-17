"""
Health check endpoint.

Used by Docker healthcheck, Kubernetes liveness/readiness probes,
and the Spring Boot backend to verify the ML service is alive.
"""

from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/health")
async def health_check(request: Request):
    """
    Basic health check — verifies service is running and models are loaded.

    Returns:
    - status: "healthy" or "degraded" (degraded = some models failed to load)
    - models: per-model load status (true = loaded, false = failed/missing)
    """
    registry = request.app.state.model_registry
    model_status = registry.status()
    all_ok = all(model_status.values())

    return {
        "status": "healthy" if all_ok else "degraded",
        "service": "echifa-ml",
        "models_ready": registry.is_ready(),
        "models": model_status,
    }