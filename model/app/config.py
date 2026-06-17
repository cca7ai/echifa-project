"""
Centralized configuration using Pydantic BaseSettings.

Why Pydantic Settings?
- Type-safe environment variable parsing
- Automatic .env file loading
- Validation at startup (fail fast if config is wrong)
- Single source of truth for all settings
"""

from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # --- General ---
    ENV: str = Field(default="development", description="Runtime environment")
    PROJECT_NAME: str = Field(default="echifa-ml", description="Project name")
    DEBUG: bool = Field(default=False)

    # --- Model Paths ---
    MODEL_WEIGHTS_PATH: str = Field(
        default="./weights",
        description="Directory containing model weight files",
    )

    # --- MinIO (for fetching uploaded documents/photos) ---
    MINIO_ENDPOINT: str = Field(default="http://minio:9000")
    MINIO_ACCESS_KEY: str = Field(default="minioadmin")
    MINIO_SECRET_KEY: str = Field(default="minioadmin")
    MINIO_BUCKET_DOCUMENTS: str = Field(default="documents")
    MINIO_BUCKET_PHOTOS: str = Field(default="photos")

    # --- Pipeline Thresholds ---
    FACE_DETECTION_CONFIDENCE: float = Field(
        default=0.95,
        description="Minimum confidence for face detection",
    )
    FACE_MATCH_THRESHOLD: float = Field(
        default=0.17,
        description="Cosine similarity threshold for face matching",
    )
    CLASSIFICATION_CONFIDENCE: float = Field(
        default=0.6,
        description="Minimum confidence for document classification",
    )
    AUTO_VALIDATION_THRESHOLD: float = Field(
        default=0.65,
        description="Score above which dossier is auto-validated",
    )
    AUTO_REJECTION_THRESHOLD: float = Field(
        default=0.20,
        description="Score below which dossier is auto-rejected",
    )

    # --- Global Scoring Weights (must sum to 1.0) ---
    WEIGHT_FACE_MATCH: float = Field(default=0.30, description="Weight: face match component")
    WEIGHT_IDENTITY_VERIFICATION: float = Field(default=0.30, description="Weight: identity verification component")
    WEIGHT_FIELD_COMPLETENESS: float = Field(default=0.15, description="Weight: OCR field completeness")
    WEIGHT_DOCUMENT_QUALITY: float = Field(default=0.15, description="Weight: document quality component")
    WEIGHT_CLASSIFICATION: float = Field(default=0.10, description="Weight: classification confidence")

    # --- Identity Field Weights (must sum to 1.0) ---
    WEIGHT_FIELD_NOM: float = Field(default=0.20)
    WEIGHT_FIELD_PRENOM: float = Field(default=0.15)
    WEIGHT_FIELD_DATE_NAISSANCE: float = Field(default=0.20)
    WEIGHT_FIELD_NUMERO_IDENTITE: float = Field(default=0.15)
    WEIGHT_FIELD_NATIONALITE: float = Field(default=0.05)
    WEIGHT_FIELD_SEXE: float = Field(default=0.10)
    WEIGHT_FIELD_DATE_EXPIRATION: float = Field(default=0.05)
    WEIGHT_FIELD_LIEU_NAISSANCE: float = Field(default=0.05)
    WEIGHT_FIELD_ADRESSE: float = Field(default=0.05)

    # --- Logging ---
    LOG_LEVEL: str = Field(default="INFO")

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
    }


# Singleton instance — import this everywhere
settings = Settings()
