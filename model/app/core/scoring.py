"""
Confidence Scoring Module — Final pipeline decision.

Stage 10: aggregates scores from all previous stages into a single
confidence score that determines the outcome of the request:
- score >= auto_validation_threshold  → Validated automatically
- score <  auto_rejection_threshold   → Rejected automatically
- between the two                     → Sent to manual review by CNAS agent

All thresholds are parameterizable by the administrator via settings.

Score components and their weights:
- Face match score (30%)        — Are the photos the same person?
- Identity verification (30%)   — Do the 3 data sources agree?
- Document quality (15%)        — Was the OCR extraction reliable?
- Classification confidence (10%) — Is this really the declared document type?
- Field completeness (15%)      — How many fields were successfully extracted?
"""

import numpy as np
from loguru import logger

from app.config import settings
from app.core.runtime_config import runtime_config


class ConfidenceScorer:
    """
    Computes a global confidence score from all pipeline outputs.

    Usage:
        scorer = ConfidenceScorer()
        result = scorer.compute(
            face_match_score=0.92,
            verification_score=0.85,
            classification_confidence=0.95,
            ocr_field_count=8,
            ocr_total_fields=11,
            anomalies=anomalies_list,
        )
        print(result.decision)  # "validee_automatiquement"
    """

    def compute(
        self,
        face_match_score: float | None = None,
        verification_score: float = 0.0,
        classification_confidence: float = 0.0,
        ocr_field_count: int = 0,
        ocr_total_fields: int = 11,
        anomalies: list = None,
        face_detected_on_photo: bool = True,
        face_detected_on_document: bool = True,
    ) -> "ScoringResult":
        """
        Compute the global confidence score.

        Args:
            face_match_score: Cosine similarity from ArcFace (0-1). None if not computed.
            verification_score: Identity verification score from Stage 9 (0-1).
            classification_confidence: Document classifier confidence (0-1).
            ocr_field_count: Number of fields successfully extracted by NER.
            ocr_total_fields: Total expected fields (default 11).
            anomalies: List of anomaly dicts from the pipeline.
            face_detected_on_photo: Was a face found on the selfie?
            face_detected_on_document: Was a face found on the document?

        Returns:
            ScoringResult with global score, component scores, and decision.
        """
        if anomalies is None:
            anomalies = []

        components = {}

        # --- Face Match Component ---
        if face_match_score is not None:
            components["face_match"] = face_match_score
        elif not face_detected_on_photo or not face_detected_on_document:
            components["face_match"] = 0.0
        else:
            components["face_match"] = 0.0

        # --- Identity Verification Component ---
        components["identity_verification"] = verification_score

        # --- Field Completeness ---
        if ocr_total_fields > 0:
            components["field_completeness"] = ocr_field_count / ocr_total_fields
        else:
            components["field_completeness"] = 0.0

        # --- Document Quality (based on classification + absence of critical anomalies) ---
        quality = classification_confidence
        critical_anomalies = [a for a in anomalies if a.get("severity") == "high"]
        medium_anomalies = [a for a in anomalies if a.get("severity") == "medium"]
        quality -= len(critical_anomalies) * 0.15
        quality -= len(medium_anomalies) * 0.05
        components["document_quality"] = max(0.0, min(1.0, quality))

        # --- Classification Confidence ---
        components["classification"] = classification_confidence

        # --- Weighted Global Score ---
        weights = runtime_config.scoring_weights
        global_score = sum(
            components[key] * weights[key]
            for key in weights
        )
        global_score = max(0.0, min(1.0, global_score))

        # --- Decision ---
        decision = self._make_decision(global_score, anomalies)

        logger.info(
            f"Scoring: global={global_score:.3f}, decision={decision}, "
            f"components={{{', '.join(f'{k}={v:.2f}' for k, v in components.items())}}}"
        )

        return ScoringResult(
            global_score=global_score,
            components=components,
            decision=decision,
            anomaly_count=len(anomalies),
            critical_anomaly_count=len(critical_anomalies),
        )

    def _make_decision(self, score: float, anomalies: list) -> str:
        """
        Determine the pipeline decision based on score and anomalies.

        Returns one of:
        - "validee_automatiquement"       — score above validation threshold
        - "rejetee_automatiquement"       — score below rejection threshold
        - "en_attente_traitement_manuel"  — between thresholds or has critical anomalies
        """
        critical = [a for a in anomalies if a.get("severity") == "high"]

        quality_issues = [a for a in anomalies
                          if a.get("field") in ("photo_quality", "document_quality")
                          and a.get("severity") == "high"]
        if quality_issues:
            return "rejetee_automatiquement"

        # Critical anomalies force manual review regardless of score
        if len(critical) >= 2:
            return "en_attente_traitement_manuel"

        thresholds = runtime_config.thresholds
        if score >= thresholds["auto_validation"] and not critical:
            return "validee_automatiquement"

        if score < thresholds["auto_rejection"]:
            return "rejetee_automatiquement"

        return "en_attente_traitement_manuel"


class ScoringResult:
    """Final pipeline scoring result."""

    def __init__(
        self,
        global_score: float,
        components: dict,
        decision: str,
        anomaly_count: int,
        critical_anomaly_count: int,
    ):
        self.global_score = global_score
        self.components = components
        self.decision = decision
        self.anomaly_count = anomaly_count
        self.critical_anomaly_count = critical_anomaly_count
