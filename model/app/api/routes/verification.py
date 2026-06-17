"""
Verification endpoint — the single entry point called by Spring Boot.

POST /api/v1/verify
Receives a complete dossier payload, runs the full ML pipeline,
and returns a structured verification result with confidence score.
"""

import time

from fastapi import APIRouter, Request, HTTPException
from loguru import logger

from app.api.schemas.requests import VerificationRequest
from app.api.schemas.responses import VerificationResponse, ErrorResponse
from app.core.pipeline import VerificationPipeline

router = APIRouter()


@router.post(
    "/verify",
    response_model=VerificationResponse,
    responses={
        422: {"model": ErrorResponse, "description": "Validation error"},
        500: {"model": ErrorResponse, "description": "Pipeline error"},
    },
    summary="Run identity verification pipeline",
    description="Processes a complete e-Chifa dossier through the ML pipeline.",
)
async def verify_identity(request: Request, payload: VerificationRequest):
    """
    Main verification endpoint.

    Flow:
    1. Receive dossier from Spring Boot backend
    2. Run full ML pipeline (preprocessing → detection → classification → OCR → NER → matching → scoring)
    3. Return structured result with decision flag
    """
    start_time = time.time()
    logger.info(f"Starting verification for dossier: {payload.dossier_id}")

    try:
        # Get model registry from app state (loaded at startup)
        registry = request.app.state.model_registry

        # Initialize and run the pipeline
        pipeline = VerificationPipeline(registry=registry)
        result = await pipeline.run(payload)

        # Add processing time
        result.processing_time_ms = (time.time() - start_time) * 1000

        logger.info(
            f"Dossier {payload.dossier_id} processed — "
            f"score: {result.global_confidence_score:.2f}, "
            f"decision: {result.decision_flag.value}, "
            f"time: {result.processing_time_ms:.0f}ms"
        )
        return result

    except ValueError as e:
        logger.warning(f"Validation error for dossier {payload.dossier_id}: {e}")
        raise HTTPException(status_code=422, detail=str(e))

    except Exception as e:
        logger.error(f"Pipeline error for dossier {payload.dossier_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail={
                "dossier_id": payload.dossier_id,
                "success": False,
                "error_code": "PIPELINE_ERROR",
                "error_message": str(e),
                "stage": "unknown",
            },
        )
