"""
Runtime configuration endpoint.

GET  /api/v1/config  — return current weights and thresholds
PUT  /api/v1/config  — update weights and thresholds in-memory (no restart needed)

Called by the Spring Boot backend whenever an admin saves new config.
"""

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.runtime_config import runtime_config

router = APIRouter()


class ConfigPayload(BaseModel):
    # Global scoring weights
    poidsCorrespondanceFaciale: float | None = Field(default=None, ge=0.0, le=1.0)
    poidsVerificationIdentite:  float | None = Field(default=None, ge=0.0, le=1.0)
    poidsCompletude:            float | None = Field(default=None, ge=0.0, le=1.0)
    poidsQualiteDocument:       float | None = Field(default=None, ge=0.0, le=1.0)
    poidsClassification:        float | None = Field(default=None, ge=0.0, le=1.0)
    # Identity field weights
    poidsChampNom:              float | None = Field(default=None, ge=0.0, le=1.0)
    poidsChampPrenom:           float | None = Field(default=None, ge=0.0, le=1.0)
    poidsChampDateNaissance:    float | None = Field(default=None, ge=0.0, le=1.0)
    poidsChampNumeroIdentite:   float | None = Field(default=None, ge=0.0, le=1.0)
    poidsChampNationalite:      float | None = Field(default=None, ge=0.0, le=1.0)
    poidsChampSexe:             float | None = Field(default=None, ge=0.0, le=1.0)
    poidsChampDateExpiration:   float | None = Field(default=None, ge=0.0, le=1.0)
    poidsChampLieuNaissance:    float | None = Field(default=None, ge=0.0, le=1.0)
    poidsChampAdresse:          float | None = Field(default=None, ge=0.0, le=1.0)
    # Thresholds
    seuilValidationAuto:        float | None = Field(default=None, ge=0.0, le=1.0)
    seuilRejetAuto:             float | None = Field(default=None, ge=0.0, le=1.0)
    seuilSimilariteFaciale:     float | None = Field(default=None, ge=0.0, le=1.0)


@router.get("/config", summary="Lire la configuration runtime du pipeline")
async def get_config():
    return runtime_config.snapshot()


@router.put("/config", summary="Mettre à jour la configuration runtime du pipeline")
async def update_config(payload: ConfigPayload):
    runtime_config.update(payload.model_dump(exclude_none=True))
    return runtime_config.snapshot()