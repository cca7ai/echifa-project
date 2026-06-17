"""
Face Extraction Module — Extract face photo from identity documents.

Uses MTCNN with sensitive settings optimized for small, printed faces
on identity documents (passports, ID cards, driver's licenses).

Benchmark results on MIDV-500 (100 document images):
    MTCNN Sensitive: 94.0% detection rate, 0.98 avg confidence, 112ms/image
    MTCNN Standard:  78.0% detection rate (too many misses on small faces)
    RetinaFace:      91.0% detection rate (comparable but heavier dependency)

Key differences from face_detection.py (Stage 2 — selfie):
    - Lower min_face_size (15 vs 20) — document faces are smaller
    - Lower thresholds (0.4/0.5/0.5 vs default) — printed faces have less detail
    - Smaller pyramid factor (0.6 vs 0.709) — better multi-scale detection
"""

import numpy as np
import cv2
from loguru import logger


class FaceExtractor:
    """
    Extracts the face photo from an identity document image.

    Stage 7 of the pipeline: after OCR/NER have processed the document,
    this module finds and crops the face for comparison with the selfie.

    Usage:
        extractor = FaceExtractor()
        result = extractor.extract(document_image)
        if result.face_detected:
            face_crop = result.face_crop  # Ready for face matching
    """

    def __init__(self):
        """Initialize MTCNN with sensitive settings for document faces."""
        import torch
        from facenet_pytorch import MTCNN

        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        self.detector = MTCNN(
            keep_all=True,
            device=self.device,
            min_face_size=15,
            thresholds=[0.4, 0.5, 0.5],
            factor=0.6,
        )

        logger.info(f"FaceExtractor loaded (MTCNN Sensitive, device={self.device})")

    def extract(self, image: np.ndarray, margin: int = 20) -> "FaceExtractionResult":
        """
        Detect and extract the largest face from a document image.

        Args:
            image: Document image (BGR format from cv2).
            margin: Pixels to add around the detected face for better crop.

        Returns:
            FaceExtractionResult with face_detected, face_crop, confidence, bbox.
        """
        try:
            rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            boxes, probs, landmarks = self.detector.detect(rgb, landmarks=True)

            if boxes is None or len(boxes) == 0:
                logger.debug("No face detected on document")
                return FaceExtractionResult(
                    face_detected=False,
                    face_crop=None,
                    confidence=0.0,
                    bbox=None,
                    landmarks=None,
                )

            # Select the largest face (most likely the ID photo, not a watermark)
            areas = [(b[2] - b[0]) * (b[3] - b[1]) for b in boxes]
            best_idx = int(np.argmax(areas))

            box = boxes[best_idx].astype(int)
            conf = float(probs[best_idx])
            lmk = landmarks[best_idx] if landmarks is not None else None

            # Crop with margin
            h, w = image.shape[:2]
            x1 = max(0, box[0] - margin)
            y1 = max(0, box[1] - margin)
            x2 = min(w, box[2] + margin)
            y2 = min(h, box[3] + margin)
            face_crop = image[y1:y2, x1:x2]

            # Validate crop
            if face_crop.size == 0:
                logger.warning("Face crop is empty after margin adjustment")
                return FaceExtractionResult(
                    face_detected=False,
                    face_crop=None,
                    confidence=0.0,
                    bbox=None,
                    landmarks=None,
                )

            logger.debug(
                f"Face extracted: {face_crop.shape[1]}x{face_crop.shape[0]}px, "
                f"conf={conf:.3f}, {len(boxes)} faces found"
            )

            return FaceExtractionResult(
                face_detected=True,
                face_crop=face_crop,
                confidence=conf,
                bbox=box,
                landmarks=lmk,
                num_faces_found=len(boxes),
            )

        except Exception as e:
            logger.error(f"Face extraction failed: {e}")
            return FaceExtractionResult(
                face_detected=False,
                face_crop=None,
                confidence=0.0,
                bbox=None,
                landmarks=None,
            )

    def extract_aligned(self, image: np.ndarray, target_size: tuple = (160, 160)) -> "FaceExtractionResult":
        """
        Extract and align face using eye landmarks.
        Produces a standardized face crop ready for embedding comparison.

        Args:
            image: Document image (BGR).
            target_size: Output face size (width, height).

        Returns:
            FaceExtractionResult with aligned face_crop.
        """
        result = self.extract(image)

        if not result.face_detected or result.landmarks is None:
            return result

        try:
            # Eye landmarks: left_eye, right_eye (indices 0, 1)
            left_eye = result.landmarks[0]
            right_eye = result.landmarks[1]

            # Compute angle between eyes
            dy = right_eye[1] - left_eye[1]
            dx = right_eye[0] - left_eye[0]
            angle = float(np.degrees(np.arctan2(dy, dx)))

            # Rotate around the midpoint of the eyes
            eye_center = (
                (left_eye[0] + right_eye[0]) / 2,
                (left_eye[1] + right_eye[1]) / 2,
            )
            h, w = image.shape[:2]
            M = cv2.getRotationMatrix2D(eye_center, angle, 1.0)
            rotated = cv2.warpAffine(image, M, (w, h), flags=cv2.INTER_CUBIC)

            # Re-crop after rotation
            box = result.bbox
            margin = 20
            x1 = max(0, box[0] - margin)
            y1 = max(0, box[1] - margin)
            x2 = min(w, box[2] + margin)
            y2 = min(h, box[3] + margin)
            aligned_crop = rotated[y1:y2, x1:x2]

            # Resize to target
            if aligned_crop.size > 0:
                aligned_crop = cv2.resize(aligned_crop, target_size, interpolation=cv2.INTER_CUBIC)
                result.face_crop = aligned_crop

        except Exception as e:
            logger.warning(f"Face alignment failed, using unaligned crop: {e}")

        return result


class FaceExtractionResult:
    """Result of face extraction from a document."""

    def __init__(
        self,
        face_detected: bool,
        face_crop: np.ndarray | None,
        confidence: float,
        bbox: np.ndarray | None,
        landmarks: np.ndarray | None = None,
        num_faces_found: int = 0,
    ):
        self.face_detected = face_detected
        self.face_crop = face_crop
        self.confidence = confidence
        self.bbox = bbox
        self.landmarks = landmarks
        self.num_faces_found = num_faces_found
