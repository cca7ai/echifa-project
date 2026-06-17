"""
Response schemas returned by the ML service.

These match the expected output format described in the pipeline document:
{
    "extracted_data": {...},
    "face_match_score": 0.92,
    "verification_score": 0.88,
    "decision_flag": "valid"
}
"""

from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class DecisionFlag(str, Enum):
    """Pipeline decision based on confidence scoring thresholds."""
    VALID = "valid"                    # Auto-validated (score >= auto_validation_threshold)
    REJECTED = "rejected"             # Auto-rejected (score < auto_rejection_threshold)
    MANUAL_REVIEW = "manual_review"   # Needs human review (score in between)


class ExtractedData(BaseModel):
    """Structured data extracted from the identity document via OCR + NER."""
    nom: Optional[str] = None
    prenom: Optional[str] = None
    date_naissance: Optional[str] = None
    numero_identite: Optional[str] = None
    nationalite: Optional[str] = None
    date_expiration: Optional[str] = None
    lieu_naissance: Optional[str] = None
    sexe: Optional[str] = None

    def to_dict(self) -> dict:
        """Convert to dict for identity verification comparison."""
        result = {}
        if self.nom: result["nom"] = self.nom
        if self.prenom: result["prenom"] = self.prenom
        if self.date_naissance: result["date_naissance"] = self.date_naissance
        if self.numero_identite: result["numero_identite"] = self.numero_identite
        if self.nationalite: result["nationalite"] = self.nationalite
        if self.sexe: result["sexe"] = self.sexe
        if self.date_expiration: result["date_expiration"] = self.date_expiration
        if self.lieu_naissance: result["lieu_naissance"] = self.lieu_naissance
        return result


class Anomaly(BaseModel):
    """Individual anomaly detected during verification."""
    field: str = Field(..., description="Field concerned (e.g., 'nom', 'face_match')")
    type: str = Field(..., description="Type of anomaly (mismatch, missing, low_quality)")
    message: str = Field(..., description="Human-readable description")
    severity: str = Field(..., description="low, medium, high")


class ClassificationResult(BaseModel):
    """Result of document type classification."""
    predicted_type: str
    confidence: float
    matches_declared: bool = Field(
        ..., description="Whether predicted type matches what user declared"
    )


class FaceDetectionResult(BaseModel):
    """Result of face detection on the photo."""
    face_detected: bool
    confidence: float = 0.0
    bbox: Optional[list[float]] = Field(None, description="Bounding box [x1, y1, x2, y2]")


class VerificationResponse(BaseModel):
    """
    Complete response from the ML verification pipeline.
    This is what Spring Boot receives and uses for decision-making.
    """
    dossier_id: str
    success: bool = Field(..., description="Whether the pipeline completed without fatal errors")

    # --- Pipeline Results ---
    face_detection: FaceDetectionResult
    classification: ClassificationResult
    extracted_data: ExtractedData
    face_match_score: float = Field(..., ge=0.0, le=1.0)
    verification_score: float = Field(..., ge=0.0, le=1.0)

    # --- Decision ---
    global_confidence_score: float = Field(..., ge=0.0, le=1.0)
    decision_flag: DecisionFlag
    anomalies: list[Anomaly] = Field(default_factory=list)

    # --- Metadata ---
    processing_time_ms: float = Field(..., description="Total pipeline processing time")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "dossier_id": "DOS-2025-000001",
                    "success": True,
                    "face_detection": {
                        "face_detected": True,
                        "confidence": 0.99,
                        "bbox": [50, 30, 200, 220],
                    },
                    "classification": {
                        "predicted_type": "carte_identite",
                        "confidence": 0.97,
                        "matches_declared": True,
                    },
                    "extracted_data": {
                        "nom": "BENALI",
                        "prenom": "Ahmed",
                        "date_naissance": "1990-05-15",
                        "numero_identite": "123456789",
                    },
                    "face_match_score": 0.92,
                    "verification_score": 0.88,
                    "global_confidence_score": 0.90,
                    "decision_flag": "valid",
                    "anomalies": [],
                    "processing_time_ms": 2340.5,
                }
            ]
        }
    }


class ErrorResponse(BaseModel):
    """Error response when the pipeline fails."""
    dossier_id: str
    success: bool = False
    error_code: str
    error_message: str
    stage: str = Field(..., description="Pipeline stage where the error occurred")
