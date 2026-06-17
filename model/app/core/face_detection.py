"""
Face Detection Module.

Detects faces in images using MTCNN (Multi-task Cascaded Convolutional Networks).

Why MTCNN?
- Best accuracy/speed trade-off for single-face verification
- Provides bounding boxes + facial landmarks (eyes, nose, mouth)
- Landmarks enable face alignment for better matching accuracy
- Works well on diverse face types and ages

Alternatives considered:
- OpenCV Haar Cascades: fast but high false-positive rate, no landmarks
- YOLO-face: faster, but overkill for single-face detection
- RetinaFace: more accurate on edge cases, but heavier

In our pipeline, this module is called twice:
1. Stage 2: verify a face exists in the submitted selfie
2. Stage 7: extract the face from the identity document photo
"""

import cv2
import numpy as np
import torch
from dataclasses import dataclass, field
from loguru import logger

# facenet_pytorch provides MTCNN as a ready-to-use PyTorch module
from facenet_pytorch import MTCNN

from app.api.schemas.responses import FaceDetectionResult


@dataclass
class FaceInfo:
    """
    Complete information about a detected face.
    
    More detailed than FaceDetectionResult — used internally
    for face cropping and alignment before matching.
    """
    bbox: list[float]                           # [x1, y1, x2, y2]
    confidence: float                           # Detection probability
    landmarks: list[list[float]] | None = None  # [[eye_l], [eye_r], [nose], [mouth_l], [mouth_r]]


class FaceDetector:
    """
    Detects faces in images and extracts face crops for matching.

    This class wraps MTCNN and provides:
    - Face detection with confidence filtering
    - Face cropping with configurable margin
    - Face alignment using eye landmarks (improves matching accuracy)
    - Support for both photo and document contexts

    Usage:
        detector = FaceDetector()

        # Simple detection check
        result = detector.detect(photo_image)
        if result.face_detected:
            print(f"Face found with {result.confidence:.1%} confidence")

        # Extract aligned face crop for matching
        face_crop = detector.extract_face_crop(photo_image)
    """

    def __init__(
        self,
        min_face_size: int = 40,
        confidence_threshold: float = 0.95,
        device: str | None = None,
    ):
        """
        Initialize the face detector.

        Args:
            min_face_size: Minimum face size in pixels to detect.
                           40px is good for selfies. Increase for large images
                           where small background faces should be ignored.
            confidence_threshold: Minimum probability to accept a detection.
                                 0.95 is strict — reduces false positives.
                                 Lower to 0.90 if missing real faces.
            device: 'cuda' or 'cpu'. None = auto-detect.
        """
        if device is None:
            device = "cuda" if torch.cuda.is_available() else "cpu"

        self.device = device
        self.confidence_threshold = confidence_threshold

        logger.info(f"Loading MTCNN face detector on {device}...")

        # MTCNN has 3 internal networks (P-Net, R-Net, O-Net)
        # thresholds control how aggressive each stage filters
        self.model = MTCNN(
            keep_all=True,              # Return ALL detected faces (not just one)
            device=device,
            min_face_size=min_face_size,
            thresholds=[0.6, 0.7, 0.7], # Default cascade thresholds
            post_process=True,           # Normalize output face tensors
            select_largest=False,        # Don't auto-select — we pick the best ourselves
        )

        logger.info("MTCNN loaded successfully")

    # ================================================================
    # PUBLIC API
    # ================================================================

    def detect(self, image: np.ndarray) -> FaceDetectionResult:
        """
        Detect the primary (highest confidence) face in an image.

        This is the method called by the pipeline for a simple
        "is there a face?" check.

        Args:
            image: Preprocessed image (BGR numpy array from OpenCV).

        Returns:
            FaceDetectionResult with:
            - face_detected: bool
            - confidence: float (0.0 to 1.0)
            - bbox: [x1, y1, x2, y2] or None
        """

        # Si l'image est déjà un petit crop, bypass MTCNN
        h, w = image.shape[:2]
        if max(h, w) <= 200:
            return FaceDetectionResult(
                face_detected=True,
                confidence=0.99,
                bbox=np.array([0, 0, w, h]),
            )

        faces = self._detect_all_faces(image)

        if not faces:
            return FaceDetectionResult(face_detected=False, confidence=0.0, bbox=None)

        # Pick the face with highest confidence
        best = max(faces, key=lambda f: f.confidence)

        if best.confidence < self.confidence_threshold:
            logger.debug(
                f"Face detected but below threshold: "
                f"{best.confidence:.3f} < {self.confidence_threshold}"
            )
            return FaceDetectionResult(
                face_detected=False,
                confidence=best.confidence,
                bbox=best.bbox,
            )

        logger.debug(f"Face detected: confidence={best.confidence:.3f}, bbox={best.bbox}")
        return FaceDetectionResult(
            face_detected=True,
            confidence=best.confidence,
            bbox=best.bbox,
        )

    def extract_face_crop(
        self,
        image: np.ndarray,
        margin_ratio: float = 0.2,
        target_size: tuple[int, int] = (160, 160),
        align: bool = True,
    ) -> np.ndarray | None:
        """
        Extract a clean, aligned face crop from an image.

        This is what we feed to the face matching model. Steps:
        1. Detect the face and its landmarks
        2. (Optional) Align the face using eye positions
        3. Crop with margin (extra context around the face)
        4. Resize to the standard size expected by the matching model

        Args:
            image: Full image containing a face (BGR).
            margin_ratio: Extra space around the face as a fraction of face size.
                         0.2 = 20% extra on each side. Helps with tight bounding boxes.
            target_size: Output crop dimensions. (160, 160) is standard for FaceNet.
            align: If True, rotate the face so eyes are horizontal.
                   Significantly improves matching accuracy.

        Returns:
            Cropped and aligned face image (BGR), or None if no face detected.
        """
        h, w = image.shape[:2]
        if max(h, w) <= 200:
            return cv2.resize(image, (160, 160))

        faces = self._detect_all_faces(image)
        if not faces:
            logger.debug("No face found for cropping")
            return None

        best = max(faces, key=lambda f: f.confidence)

        # Apply alignment if landmarks are available
        if align and best.landmarks is not None:
            image = self._align_face(image, best.landmarks)
            # Re-detect after alignment (bbox may have shifted)
            faces = self._detect_all_faces(image)
            if not faces:
                return None
            best = max(faces, key=lambda f: f.confidence)

        # Crop with margin
        crop = self._crop_face(image, best.bbox, margin_ratio)
        if crop is None or crop.size == 0:
            return None

        # Resize to target
        crop = cv2.resize(crop, target_size, interpolation=cv2.INTER_CUBIC)

        return crop

    def detect_with_visualization(
        self, image: np.ndarray, output_path: str | None = None
    ) -> tuple[FaceDetectionResult, np.ndarray]:
        """
        Detect faces and draw bounding boxes + landmarks on the image.

        Useful for debugging — see exactly what the model detects.

        Args:
            image: Input image (BGR).
            output_path: If provided, save the annotated image to this path.

        Returns:
            Tuple of (detection_result, annotated_image).
        """
        # Make a copy so we don't modify the original
        annotated = image.copy()
        faces = self._detect_all_faces(image)

        if not faces:
            cv2.putText(
                annotated, "No face detected", (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2,
            )
            result = FaceDetectionResult(face_detected=False, confidence=0.0)
        else:
            best = max(faces, key=lambda f: f.confidence)

            for i, face in enumerate(faces):
                x1, y1, x2, y2 = [int(c) for c in face.bbox]

                # Green for best face, yellow for others
                is_best = (face == best)
                color = (0, 255, 0) if is_best else (0, 255, 255)
                thickness = 2 if is_best else 1

                # Bounding box
                cv2.rectangle(annotated, (x1, y1), (x2, y2), color, thickness)

                # Confidence label
                label = f"{face.confidence:.2f}"
                if is_best:
                    label = f"BEST: {label}"
                cv2.putText(
                    annotated, label, (x1, y1 - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1,
                )

                # Landmarks (small circles on eyes, nose, mouth corners)
                if face.landmarks is not None:
                    landmark_colors = [
                        (255, 0, 0),    # left eye — blue
                        (0, 0, 255),    # right eye — red
                        (0, 255, 0),    # nose — green
                        (255, 255, 0),  # mouth left — cyan
                        (0, 255, 255),  # mouth right — yellow
                    ]
                    for j, (lx, ly) in enumerate(face.landmarks):
                        cv2.circle(annotated, (int(lx), int(ly)), 3, landmark_colors[j], -1)

            result = FaceDetectionResult(
                face_detected=best.confidence >= self.confidence_threshold,
                confidence=best.confidence,
                bbox=best.bbox,
            )

        if output_path:
            cv2.imwrite(output_path, annotated)
            logger.debug(f"Annotated image saved to {output_path}")

        return result, annotated

    # ================================================================
    # INTERNAL METHODS
    # ================================================================

    def _detect_all_faces(self, image: np.ndarray) -> list[FaceInfo]:
        """
        Run MTCNN and return all detected faces with metadata.

        MTCNN expects RGB input, but OpenCV loads as BGR.
        We handle the conversion here.
        """
        try:
            # BGR → RGB (MTCNN expects RGB)
            rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

            # MTCNN returns:
            # - boxes: Nx4 tensor of [x1, y1, x2, y2] or None
            # - probs: N tensor of confidence scores or None
            # - landmarks: Nx5x2 tensor of facial landmarks or None
            boxes, probs, landmarks = self.model.detect(rgb, landmarks=True)

            if boxes is None or len(boxes) == 0:
                return []

            faces = []
            for i in range(len(boxes)):
                face = FaceInfo(
                    bbox=boxes[i].tolist(),
                    confidence=float(probs[i]),
                    landmarks=landmarks[i].tolist() if landmarks is not None else None,
                )
                faces.append(face)

            logger.debug(f"MTCNN detected {len(faces)} face(s)")
            return faces

        except Exception as e:
            logger.error(f"MTCNN detection failed: {e}")
            return []

    @staticmethod
    def _crop_face(
        image: np.ndarray, bbox: list[float], margin_ratio: float = 0.2
    ) -> np.ndarray | None:
        """
        Crop a face region from the image with margin.

        The margin adds extra context around the tight bounding box,
        which helps face recognition models that expect some background.

        Args:
            image: Full image.
            bbox: [x1, y1, x2, y2] bounding box.
            margin_ratio: Extra space as fraction of face size.
        """
        x1, y1, x2, y2 = [int(c) for c in bbox]
        face_w = x2 - x1
        face_h = y2 - y1

        # Add margin
        margin_x = int(face_w * margin_ratio)
        margin_y = int(face_h * margin_ratio)

        # Clamp to image bounds
        h, w = image.shape[:2]
        x1 = max(0, x1 - margin_x)
        y1 = max(0, y1 - margin_y)
        x2 = min(w, x2 + margin_x)
        y2 = min(h, y2 + margin_y)

        crop = image[y1:y2, x1:x2]
        if crop.size == 0:
            return None
        return crop

    @staticmethod
    def _align_face(image: np.ndarray, landmarks: list[list[float]]) -> np.ndarray:
        """
        Align face so that both eyes are on a horizontal line.

        Why alignment matters:
        - Face recognition models are trained on aligned faces
        - A tilted face produces a different embedding than the same face upright
        - Alignment can improve matching accuracy by 5-10%

        Algorithm:
        1. Get left and right eye positions from landmarks
        2. Compute the angle between the eyes
        3. Rotate the entire image to make eyes level
        """
        if len(landmarks) < 2:
            return image

        # landmarks[0] = left eye, landmarks[1] = right eye
        left_eye = np.array(landmarks[0])
        right_eye = np.array(landmarks[1])

        # Angle between eyes
        delta = right_eye - left_eye
        angle = float(np.degrees(np.arctan2(delta[1], delta[0])))

        # Only align if the tilt is noticeable but not extreme
        if abs(angle) < 0.5 or abs(angle) > 30:
            return image

        # Rotate around the midpoint between the eyes
        mid = (left_eye + right_eye) / 2
        center = (float(mid[0]), float(mid[1]))
        h, w = image.shape[:2]
        M = cv2.getRotationMatrix2D(center, angle, 1.0)

        aligned = cv2.warpAffine(
            image, M, (w, h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REPLICATE,
        )

        logger.debug(f"Face aligned by {angle:.1f}°")
        return aligned
