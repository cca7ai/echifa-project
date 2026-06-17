"""
FastAPI dependency injection.

Provides shared resources (model registry, config) to route handlers
without coupling them to global state.
"""

from fastapi import Request

from app.models.registry import ModelRegistry


def get_model_registry(request: Request) -> ModelRegistry:
    """Inject the model registry loaded at startup."""
    return request.app.state.model_registry
