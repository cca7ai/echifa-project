"""
Face Matching Module — Compare faces using ArcFace embeddings.

Compares the selfie photo, the document photo, and optionally
the CNAS database photo to verify identity.

Benchmark results on MIDV-500 + LFW (250 pairs):
    ArcFace: AUC=1.000, accuracy=99.6%, threshold=0.17, 47ms/pair
    FaceNet: second place
    VGG-Face: third place

ArcFace (via InsightFace) produces 512-dimensional face embeddings.
Similarity is measured using cosine similarity.
"""

import numpy as np
import cv2
from loguru import logger

from app.config import settings


class FaceMatcher:
    """
    Compares face embeddings to determine if two faces belong to the same person.

    Usage:
        matcher = FaceMatcher()
        result = matcher.compare(selfie_crop, document_crop)
        if result.is_match:
            print(f"Same person (score={result.score:.2f})")

        # Three-way comparison (selfie, document, CNAS photo)
        result = matcher.compare_three_way(selfie_crop, document_crop, cnas_crop)
    """

    def __init__(self):
        """Load ArcFace model via InsightFace."""
        from insightface.app import FaceAnalysis

        self.face_app = FaceAnalysis(
            name="buffalo_l",
            providers=["CUDAExecutionProvider", "CPUExecutionProvider"],
        )
        self.face_app.prepare(ctx_id=0, det_size=(160, 160))

        logger.info("FaceMatcher loaded (ArcFace via InsightFace)")

    def compare(
        self,
        face_a: np.ndarray,
        face_b: np.ndarray,
    ) -> "FaceMatchResult":
        """
        Compare two face crops and return a similarity score.

        Args:
            face_a: First face crop (BGR, any size).
            face_b: Second face crop (BGR, any size).

        Returns:
            FaceMatchResult with score, is_match, and embeddings.
        """
        emb_a = self._get_embedding(face_a)
        emb_b = self._get_embedding(face_b)

        if emb_a is None or emb_b is None:
            logger.warning("Could not extract embedding from one or both faces")
            return FaceMatchResult(
                score=0.0,
                is_match=False,
                embedding_a=emb_a,
                embedding_b=emb_b,
            )

        score = self._cosine_similarity(emb_a, emb_b)
        is_match = score >= settings.FACE_MATCH_THRESHOLD

        logger.debug(
            f"Face match: score={score:.3f}, "
            f"threshold={settings.FACE_MATCH_THRESHOLD}, match={is_match}"
        )

        return FaceMatchResult(
            score=score,
            is_match=is_match,
            embedding_a=emb_a,
            embedding_b=emb_b,
        )

    def compare_three_way(
        self,
        selfie_crop: np.ndarray,
        document_crop: np.ndarray,
        cnas_crop: np.ndarray | None = None,
    ) -> "ThreeWayMatchResult":
        """
        Three-way face comparison: selfie vs document vs CNAS photo.

        Args:
            selfie_crop: Face from the uploaded selfie (Stage 2).
            document_crop: Face extracted from the identity document (Stage 7).
            cnas_crop: Face from CNAS database (optional, may not exist).

        Returns:
            ThreeWayMatchResult with individual scores and overall decision.
        """
        # Selfie vs Document (always performed)
        selfie_doc = self.compare(selfie_crop, document_crop)

        # Selfie vs CNAS (if CNAS photo exists)
        selfie_cnas = None
        if cnas_crop is not None:
            selfie_cnas = self.compare(selfie_crop, cnas_crop)

        # Document vs CNAS (if CNAS photo exists)
        doc_cnas = None
        if cnas_crop is not None:
            doc_cnas = self.compare(document_crop, cnas_crop)

        # Overall decision: weighted combination
        scores = [selfie_doc.score]
        if selfie_cnas is not None:
            scores.append(selfie_cnas.score)
        if doc_cnas is not None:
            scores.append(doc_cnas.score)

        overall_score = float(np.mean(scores))
        overall_match = overall_score >= settings.FACE_MATCH_THRESHOLD

        return ThreeWayMatchResult(
            selfie_vs_document=selfie_doc,
            selfie_vs_cnas=selfie_cnas,
            document_vs_cnas=doc_cnas,
            overall_score=overall_score,
            overall_match=overall_match,
        )

    def get_embedding(self, face_crop: np.ndarray) -> np.ndarray | None:
        """Public method to get embedding for a face crop."""
        return self._get_embedding(face_crop)

    def _get_embedding(self, face_crop: np.ndarray) -> np.ndarray | None:
        """Extract ArcFace embedding from a face crop."""
        try:
            if face_crop is None or face_crop.size == 0:
                return None

            # Pad the crop to help InsightFace's internal face detector
            h, w = face_crop.shape[:2]
            padded = cv2.copyMakeBorder(
                face_crop, h // 4, h // 4, w // 4, w // 4,
                cv2.BORDER_CONSTANT, value=(128, 128, 128),
            )

            faces = self.face_app.get(padded)
            if not faces:
                faces = self.face_app.get(face_crop)
            if not faces:
                return None

            return faces[0].embedding

        except Exception as e:
            logger.error(f"Embedding extraction failed: {e}")
            return None

    @staticmethod
    def _cosine_similarity(emb1: np.ndarray, emb2: np.ndarray) -> float:
        """Cosine similarity between two embeddings. Returns value in [-1, 1]."""
        dot = np.dot(emb1, emb2)
        norm = np.linalg.norm(emb1) * np.linalg.norm(emb2)
        if norm == 0:
            return 0.0
        return float(dot / norm)


class FaceMatchResult:
    """Result of a pairwise face comparison."""

    def __init__(
        self,
        score: float,
        is_match: bool,
        embedding_a: np.ndarray | None = None,
        embedding_b: np.ndarray | None = None,
    ):
        self.score = score
        self.is_match = is_match
        self.embedding_a = embedding_a
        self.embedding_b = embedding_b


class ThreeWayMatchResult:
    """Result of a three-way face comparison (selfie, document, CNAS)."""

    def __init__(
        self,
        selfie_vs_document: FaceMatchResult,
        selfie_vs_cnas: FaceMatchResult | None,
        document_vs_cnas: FaceMatchResult | None,
        overall_score: float,
        overall_match: bool,
    ):
        self.selfie_vs_document = selfie_vs_document
        self.selfie_vs_cnas = selfie_vs_cnas
        self.document_vs_cnas = document_vs_cnas
        self.overall_score = overall_score
        self.overall_match = overall_match
