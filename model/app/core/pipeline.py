"""
Verification Pipeline — Orchestrator.

Coordinates the execution of all ML stages in the correct order,
handles early termination (e.g., no face detected), and aggregates
results into the final verification response.

Pipeline stages (matching the architecture diagram):
1. Preprocessing (resize, normalize, deskew)
2. Face Detection (MTCNN on selfie)
3. Document Classification (MobileNetV3)
4. Consistency Check (declared type vs predicted type)
5. OCR (EasyOCR text extraction)
6. NER (Combined v2 field extraction)
7. Face Extraction (MTCNN Sensitive on document)
8. Face Matching (ArcFace comparison)
9. Identity Verification (cross-check 3 sources)
10. Confidence Scoring (weighted aggregate → decision)
"""

import time

import numpy as np
from loguru import logger

from app.api.schemas.requests import VerificationRequest
from app.api.schemas.responses import (
    VerificationResponse,
    DecisionFlag,
    ExtractedData,
    FaceDetectionResult,
    ClassificationResult,
    Anomaly,
)
from app.config import settings
from app.core.preprocessing import ImagePreprocessor
from app.core.face_detection import FaceDetector
from app.core.document_classifier import DocumentClassifier
from app.core.ocr_engine import OCREngine
from app.core.ner_extractor import NERExtractor
from app.core.face_extraction import FaceExtractor
from app.core.face_matching import FaceMatcher
from app.core.identity_verifier import IdentityVerifier
from app.core.scoring import ConfidenceScorer
from app.models.registry import ModelRegistry
from app.utils.image_utils import decode_base64_image


class VerificationPipeline:
    """
    Orchestrates the full identity verification pipeline.

    Design decisions:
    - Each stage is a separate class (Single Responsibility)
    - Pipeline fails fast on critical errors (no face, invalid document)
    - Non-critical errors are collected as anomalies
    - All thresholds are parameterizable via settings (admin configurable)
    - ML-heavy components are reused from the registry (loaded once at startup)
      to avoid reloading MTCNN / EasyOCR / ArcFace on every request
    """

    def __init__(self, registry: ModelRegistry):
        # Lightweight components — cheap to instantiate per request
        self.preprocessor = ImagePreprocessor()
        self.ner_extractor = NERExtractor()
        self.identity_verifier = IdentityVerifier()
        self.scorer = ConfidenceScorer()

        # ML-heavy components — reuse from registry (loaded once at startup)
        # Fall back to creating a new instance if the registry entry is None
        # (e.g. a model failed to load or weights are missing)
        self.face_detector: FaceDetector = (
            registry.get("face_detector") or FaceDetector()
        )
        self.classifier: DocumentClassifier = (
            registry.get("document_classifier") or DocumentClassifier()
        )
        self.ocr_engine: OCREngine = (
            registry.get("ocr_engine") or OCREngine()
        )
        self.face_extractor: FaceExtractor = (
            registry.get("face_extractor") or FaceExtractor()
        )
        self.face_matcher: FaceMatcher = (
            registry.get("face_matcher") or FaceMatcher()
        )

    async def run(self, request: VerificationRequest) -> VerificationResponse:
        """Execute the full verification pipeline."""
        start_time = time.time()
        anomalies: list[Anomaly] = []

        # ==============================================================
        # STAGE 1: Decode & Preprocess Images
        # ==============================================================
        logger.info(f"[{request.dossier_id}] Stage 1: Preprocessing")
        photo_raw = decode_base64_image(request.photo_base64)
        document_raw = decode_base64_image(request.document_base64)

        photo_result = self.preprocessor.process_photo(photo_raw)
        doc_result = self.preprocessor.process_document(document_raw, doc_type=str(request.declared_document_type))

        # Quality warnings (non-blocking)
        if not photo_result.quality.is_acceptable:
            for issue in photo_result.quality.issues:
                anomalies.append(Anomaly(
                    field="photo_quality", type="low_quality",
                    message=issue, severity="medium",
                ))
        if not doc_result.quality.is_acceptable:
            for issue in doc_result.quality.issues:
                anomalies.append(Anomaly(
                    field="document_quality", type="low_quality",
                    message=issue, severity="medium",
                ))

        photo_processed = photo_result.image
        document_processed = doc_result.image
        document_binary = doc_result.binary_image

        # ==============================================================
        # STAGE 2: Face Detection on Selfie
        # ==============================================================
        logger.info(f"[{request.dossier_id}] Stage 2: Face Detection")
        face_result = self.face_detector.detect(photo_processed)

        if not face_result.face_detected:
            logger.warning(f"[{request.dossier_id}] No face detected → pipeline terminated")
            return self._build_error_response(
                request, start_time,
                "Aucun visage détecté sur la photo fournie",
                stage="face_detection",
            )

        # Extract the selfie face crop for matching later
        selfie_crop = self.face_detector.extract_face_crop(photo_processed)

        # ==============================================================
        # STAGE 3: Document Classification
        # ==============================================================
        logger.info(f"[{request.dossier_id}] Stage 3: Document Classification")
        classification = self.classifier.classify(document_processed)

        # ==============================================================
        # STAGE 4: Validity & Consistency Check
        # ==============================================================
        logger.info(f"[{request.dossier_id}] Stage 4: Validity & Consistency Check")
        declared = request.declared_document_type.value
        predicted = classification.predicted_type

        # GATE: document not recognized as identity document → terminate
        if classification.confidence < settings.CLASSIFICATION_CONFIDENCE:
            logger.warning(
                f"[{request.dossier_id}] Invalid document: "
                f"confidence {classification.confidence:.3f} < {settings.CLASSIFICATION_CONFIDENCE}"
            )
            return self._build_error_response(
                request, start_time,
                f"Document non reconnu comme pièce d'identité valide "
                f"(confiance: {classification.confidence:.0%})",
                stage="classification",
            )

        # Consistency: declared vs predicted — anomaly, not a blocker
        if declared != predicted:
            matches_declared = False
            anomalies.append(Anomaly(
                field="document_type", type="mismatch",
                message=(
                    f"Type déclaré '{declared}' ≠ type détecté '{predicted}' "
                    f"(confiance: {classification.confidence:.0%})"
                ),
                severity="medium",
            ))
        else:
            matches_declared = True

        classification_result = ClassificationResult(
            predicted_type=predicted,
            confidence=classification.confidence,
            matches_declared=matches_declared,
        )

        # ==============================================================
        # STAGE 5: OCR
        # ==============================================================
        logger.info(f"[{request.dossier_id}] Stage 5: OCR")
        ocr_input = document_binary if document_binary is not None else document_processed
        raw_text = self.ocr_engine.extract_text(
            ocr_input, doc_type=predicted,
        )
        ocr_detections = self.ocr_engine.extract_text_detailed(document_processed)
        image_height = document_processed.shape[0]

        # ==============================================================
        # STAGE 6: NER
        # ==============================================================
        logger.info(f"[{request.dossier_id}] Stage 6: NER")
        if ocr_detections:
            for det in ocr_detections:
                y_center = np.mean([p[1] for p in det["bbox"]])
                det["y_pct"] = y_center / image_height * 100
            extracted_data = self.ner_extractor.extract_with_detections(
                raw_text, ocr_detections, image_height,
            )
        else:
            extracted_data = self.ner_extractor.extract(raw_text, doc_type=predicted)

        # ==============================================================
        # STAGE 7: Face Extraction from Document
        # ==============================================================
        logger.info(f"[{request.dossier_id}] Stage 7: Face Extraction from Document")
        doc_face_result = self.face_extractor.extract_aligned(document_processed)

        if not doc_face_result.face_detected:
            anomalies.append(Anomaly(
                field="document_face", type="not_detected",
                message="Aucun visage détecté sur le document d'identité",
                severity="high",
            ))

        # ==============================================================
        # STAGE 8: Face Matching
        # ==============================================================
        logger.info(f"[{request.dossier_id}] Stage 8: Face Matching")
        face_match = None
        face_match_score = 0.0

        if doc_face_result.face_detected and selfie_crop is not None:
            cnas_crop = self._load_cnas_photo(request.cnas_data.photo_url)

            face_match = self.face_matcher.compare_three_way(
                selfie_crop=selfie_crop,
                document_crop=doc_face_result.face_crop,
                cnas_crop=cnas_crop,
            )
            face_match_score = face_match.overall_score

            if not face_match.overall_match:
                anomalies.append(Anomaly(
                    field="face_match", type="mismatch",
                    message=f"Visages non concordants (score: {face_match_score:.2f})",
                    severity="high",
                ))
        else:
            logger.warning(f"[{request.dossier_id}] Face matching skipped (missing face crop)")

        # ==============================================================
        # STAGE 9: Identity Verification
        # ==============================================================
        logger.info(f"[{request.dossier_id}] Stage 9: Identity Verification")

        form_dict = {
            "nom": request.form_data.nom_latin,
            "prenom": request.form_data.prenom_latin,
            "date_naissance": request.form_data.date_naissance,
            "numero_identite": request.form_data.numero_identite,
            "nationalite": request.form_data.nationalite,
        }

        cnas_dict = {
            "nom": request.cnas_data.nom_latin,
            "prenom": request.cnas_data.prenom_latin,
            "date_naissance": request.cnas_data.date_naissance,
        }

        verification = self.identity_verifier.verify(
            extracted=extracted_data.to_dict(),
            form_data=form_dict,
            cnas_data=cnas_dict,
        )

        for anomaly_data in verification.anomalies:
            anomalies.append(Anomaly(
                field=anomaly_data["field"],
                type=anomaly_data["status"],
                message=anomaly_data.get("message", ""),
                severity=anomaly_data["severity"],
            ))

        # ==============================================================
        # STAGE 10: Confidence Scoring
        # ==============================================================
        logger.info(f"[{request.dossier_id}] Stage 10: Confidence Scoring")
        scoring = self.scorer.compute(
            face_match_score=face_match_score if face_match else None,
            verification_score=verification.score,
            classification_confidence=classification.confidence,
            ocr_field_count=len(extracted_data.to_dict()),
            anomalies=[a.model_dump() for a in anomalies],
            face_detected_on_photo=face_result.face_detected,
            face_detected_on_document=doc_face_result.face_detected,
        )

        decision_map = {
            "validee_automatiquement": DecisionFlag.VALID,
            "rejetee_automatiquement": DecisionFlag.REJECTED,
            "en_attente_traitement_manuel": DecisionFlag.MANUAL_REVIEW,
        }
        decision = decision_map.get(scoring.decision, DecisionFlag.MANUAL_REVIEW)

        elapsed = (time.time() - start_time) * 1000
        logger.info(
            f"[{request.dossier_id}] Pipeline complete: "
            f"score={scoring.global_score:.3f}, decision={decision.value}, "
            f"anomalies={len(anomalies)}, time={elapsed:.0f}ms"
        )

        # ==============================================================
        # BUILD RESPONSE
        # ==============================================================
        return VerificationResponse(
            dossier_id=request.dossier_id,
            success=True,
            face_detection=FaceDetectionResult(
                face_detected=face_result.face_detected,
                confidence=face_result.confidence,
                bbox=face_result.bbox,
            ),
            classification=classification_result,
            extracted_data=extracted_data,
            face_match_score=face_match_score,
            verification_score=verification.score,
            global_confidence_score=scoring.global_score,
            decision_flag=decision,
            anomalies=anomalies,
            processing_time_ms=elapsed,
        )

    def _load_cnas_photo(self, photo_url: str | None) -> np.ndarray | None:
        """
        Load CNAS photo from MinIO storage.
        Returns the face crop or None if unavailable.
        """
        if not photo_url:
            return None
        try:
            # TODO: Implement MinIO client when infrastructure is ready
            # from app.utils.minio_client import fetch_image
            # image = fetch_image(photo_url)
            # return self.face_extractor.extract(image).face_crop
            logger.debug(f"CNAS photo loading not yet implemented: {photo_url}")
            return None
        except Exception as e:
            logger.warning(f"Could not load CNAS photo: {e}")
            return None

    def _build_error_response(
        self,
        request: VerificationRequest,
        start_time: float,
        error_msg: str,
        stage: str = "unknown",
    ) -> VerificationResponse:
        """Build a response for pipeline termination scenarios."""
        elapsed = (time.time() - start_time) * 1000
        return VerificationResponse(
            dossier_id=request.dossier_id,
            success=False,
            face_detection=FaceDetectionResult(
                face_detected=False, confidence=0.0, bbox=None,
            ),
            classification=ClassificationResult(
                predicted_type="unknown", confidence=0.0, matches_declared=False,
            ),
            extracted_data=ExtractedData(),
            face_match_score=0.0,
            verification_score=0.0,
            global_confidence_score=0.0,
            decision_flag=DecisionFlag.REJECTED,
            anomalies=[Anomaly(
                field=stage, type="pipeline_error",
                message=error_msg, severity="high",
            )],
            processing_time_ms=elapsed,
        )
