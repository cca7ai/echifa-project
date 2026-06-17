"""
Image Preprocessing Module.

Handles all image preparation before ML model inference:
- Quality assessment (reject unusable images early)
- EXIF orientation correction
- Resize with aspect ratio preservation
- Pixel normalization (CLAHE)
- Deskewing (documents)
- Noise reduction (documents)

Two processing modes:
- Photo mode  → optimize for face detection/matching (CLAHE + resize)
- Document mode → optimize for OCR and classification
  (denoise → deskew → binarize → morphological cleanup)

Document pipeline adapted from the Robust Document OCR Preprocessing notebook
(tested on MIDV-500, 96% text retention rate with adaptive thresholding).

Photo pipeline kept lightweight — face detection models are robust to
minor quality issues, and heavy preprocessing can actually hurt matching.
"""

import cv2
import numpy as np
from pathlib import Path
from dataclasses import dataclass, field
from loguru import logger


@dataclass
class QualityReport:
    """
    Image quality assessment results.

    Returned by assess_quality(), so the pipeline can decide
    whether to proceed or flag the image as low quality.
    """
    is_acceptable: bool
    brightness: float       # 0-255, ideal range: 80-200
    contrast: float         # std dev of pixel values, ideal: > 40
    sharpness: float        # Laplacian variance, ideal: > 50
    resolution_ok: bool     # meets minimum dimensions
    issues: list[str] = field(default_factory=list)


@dataclass
class PreprocessingResult:
    """
    Complete output of the preprocessing pipeline.

    Carries both the processed image and metadata about
    what transformations were applied — useful for debugging
    and for the pipeline to know what happened upstream.
    """
    image: np.ndarray  # Final preprocessed image
    quality: QualityReport  # Quality assessment
    rotation_angle: float = 0.0  # Deskew angle applied
    was_orientation_corrected: bool = False
    original_size: tuple = (0, 0)  # (w, h) before processing
    output_size: tuple = (0, 0)  # (w, h) after processing
    # For OCR: the binarized version (grayscale, thresholded)
    binary_image: np.ndarray | None = None


class ImagePreprocessor:
    """
    Prepares images for downstream ML models.

    Usage:
        preprocessor = ImagePreprocessor()

        # For a portrait photo
        photo = preprocessor.process(image, is_document=False)

        # For an identity document
        document = preprocessor.process(image, is_document=True)

        # Check quality before processing
        report = preprocessor.assess_quality(image)
        if not report.is_acceptable:
            print(f"Quality issues: {report.issues}")

        # Debug mode: saves each step as an image file
        result = preprocessor.process_with_debug(image, is_document=True, output_dir="./debug")
    """

    # Output sizes
    PHOTO_SIZE = (640, 640)
    DOCUMENT_SIZE = (1024, 1024)

    # Quality thresholds
    MIN_RESOLUTION = (200, 200)
    MIN_BRIGHTNESS = 40
    MAX_BRIGHTNESS = 220
    MIN_CONTRAST = 30
    MIN_SHARPNESS = 30

    # ================================================================
    # PUBLIC API
    # ================================================================

    def process(self, image: np.ndarray, is_document: bool = False) -> np.ndarray:
        """
        Simple interface — returns just the processed image.
        For backward compatibility with the pipeline.
        """
        result = self.process_document(image) if is_document else self.process_photo(image)
        return result.image

    def process_photo(self, image: np.ndarray) -> PreprocessingResult:
        """
        Preprocess a portrait photo for face detection and matching.

        Pipeline: validate → grayscale fix → resize → CLAHE normalize

        Light touch — face models (MTCNN, ArcFace) are trained on diverse
        photos and handle moderate quality issues. Heavy preprocessing
        (binarization, denoising) would actually hurt face matching.
        """
        self._validate_input(image)
        original_size = (image.shape[1], image.shape[0])
        quality = self.assess_quality(image)

        if len(image.shape) == 2:
            image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)

        image = self._resize(image, self.PHOTO_SIZE)
        image = self._normalize_clahe_color(image)

        return PreprocessingResult(
            image=image,
            quality=quality,
            original_size=original_size,
            output_size=(image.shape[1], image.shape[0]),
        )

    def process_document(self, image: np.ndarray, doc_type: str = "") -> PreprocessingResult:
        """
        Preprocess an identity document for classification + OCR.

        Pipeline (from notebook, tested on MIDV-500 with 96% text retention):
        1. Validate + orientation fix
        2. Denoise BEFORE binarization (NLM on grayscale — preserves edges)
        3. Deskew using Hough Transform (more robust than minAreaRect)
        4. Resize to standard size
        5. Binarize with adaptive thresholding (handles uneven lighting)
        6. Morphological cleanup (gentle: 2x2 kernel, 1 iteration)

        Returns both a color version (for classification/face extraction)
        and a binary version (for OCR).
        """
        self._validate_input(image)
        original_size = (image.shape[1], image.shape[0])
        quality = self.assess_quality(image)

        if len(image.shape) == 2:
            image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)

        # Step 1: Orientation correction
        image, was_corrected = self._correct_orientation(image, doc_type=doc_type)

        # Step 2: Denoise BEFORE binarization
        # Key insight from notebook: denoising on grayscale before thresholding
        # preserves text structure much better than denoising after.
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        denoised_gray = cv2.fastNlMeansDenoising(gray, h=10)
        # Rebuild color version from denoised luminance for classification
        denoised_color = self._apply_denoised_luminance(image, denoised_gray)

        # Step 3: Deskew using Hough Transform
        deskewed_color, angle = self._deskew_hough(denoised_color)

        # Step 4: Resize
        resized = self._resize(deskewed_color, self.DOCUMENT_SIZE)

        # Step 5 & 6: Binarize + morphological cleanup (for OCR)
        binary = self._binarize_adaptive(resized)
        binary = self._morphological_cleanup(binary)

        return PreprocessingResult(
            image=resized,  # Color version for classification
            binary_image=binary,  # Binary version for OCR
            quality=quality,
            rotation_angle=angle,
            was_orientation_corrected=was_corrected,
            original_size=original_size,
            output_size=(resized.shape[1], resized.shape[0]),
        )

    def assess_quality(self, image: np.ndarray) -> QualityReport:
        """
        Assess image quality BEFORE processing.

        This is a cheap check (< 1ms) that catches obviously bad images
        before we waste compute on model inference. Call it early to reject bad images.

        Args:
            image: Raw input image (BGR).

        Returns:
            QualityReport with metrics and pass/fail status.
        """
        issues = []

        # --- Resolution ---
        h, w = image.shape[:2]
        resolution_ok = w >= self.MIN_RESOLUTION[0] and h >= self.MIN_RESOLUTION[1]
        if not resolution_ok:
            issues.append(
                f"Résolution trop faible: {w}x{h} "
                f"(minimum: {self.MIN_RESOLUTION[0]}x{self.MIN_RESOLUTION[1]})"
            )

        # Convert to grayscale for pixel analysis
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image

        # --- Brightness: mean pixel intensity ---
        brightness = float(np.mean(gray))
        if brightness < self.MIN_BRIGHTNESS:
            issues.append(f"Image trop sombre ({brightness:.0f}/255)")
        elif brightness > self.MAX_BRIGHTNESS:
            issues.append(f"Image surexposée ({brightness:.0f}/255)")

        # --- Contrast: standard deviation of pixel values ---
        # A uniform gray image has contrast ~0, a high-contrast image has contrast ~60+
        contrast = float(np.std(gray))
        if contrast < self.MIN_CONTRAST:
            issues.append(f"Contraste insuffisant ({contrast:.0f})")

        # --- Sharpness: variance of Laplacian ---
        # The Laplacian highlights edges. Blurry images have fewer edges → lower variance.
        # This is the most reliable simple blur detector available.
        sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        if sharpness < self.MIN_SHARPNESS:
            issues.append(f"Image floue (netteté: {sharpness:.0f}, minimum: {self.MIN_SHARPNESS})")

        return QualityReport(
            is_acceptable=len(issues) == 0,
            brightness=brightness,
            contrast=contrast,
            sharpness=sharpness,
            resolution_ok=resolution_ok,
            issues=issues,
        )

    def process_with_debug(
        self, image: np.ndarray, is_document: bool = False, output_dir: str = "./debug", doc_type: str = ""
    ) -> np.ndarray:
        """
        Same as process(), but saves intermediate results for visual inspection.

        Creates numbered images in output_dir so you can see exactly
        what each preprocessing step does to your image.
        Essential during development — run this on your test images.

        Args:
            image: Input image (BGR).
            is_document: Document or photo mode.
            output_dir: Directory to save debug images.

        Returns:
            Final preprocessed image.
        """
        debug_path = Path(output_dir)
        debug_path.mkdir(parents=True, exist_ok=True)

        self._validate_input(image)
        cv2.imwrite(str(debug_path / "00_original.jpg"), image)

        # Save quality report
        report = self.assess_quality(image)
        report_lines = [
                           f"Acceptable: {report.is_acceptable}",
                           f"Brightness: {report.brightness:.1f}/255",
                           f"Contrast: {report.contrast:.1f}",
                           f"Sharpness: {report.sharpness:.1f}",
                           f"Resolution OK: {report.resolution_ok}",
                       ] + [f"⚠ {issue}" for issue in report.issues]
        (debug_path / "00_quality_report.txt").write_text("\n".join(report_lines))

        if len(image.shape) == 2:
            image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)

        if is_document:
            image, _ = self._correct_orientation(image, doc_type=doc_type)
            cv2.imwrite(str(debug_path / "01_orientation.jpg"), image)

            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            denoised_gray = cv2.fastNlMeansDenoising(gray, h=10)
            denoised_color = self._apply_denoised_luminance(image, denoised_gray)
            cv2.imwrite(str(debug_path / "02_denoised.jpg"), denoised_color)

            deskewed, angle = self._deskew_hough(denoised_color)
            cv2.imwrite(str(debug_path / "03_deskewed.jpg"), deskewed)
            (debug_path / "03_deskew_angle.txt").write_text(f"Angle: {angle:.2f}°")

            resized = self._resize(deskewed, self.DOCUMENT_SIZE)
            cv2.imwrite(str(debug_path / "04_resized.jpg"), resized)

            binary = self._binarize_adaptive(resized)
            cv2.imwrite(str(debug_path / "05_binarized.jpg"), binary)

            final = self._morphological_cleanup(binary)
            cv2.imwrite(str(debug_path / "06_cleaned_final.jpg"), final)

            image = resized
        else:
            image = self._resize(image, self.PHOTO_SIZE)
            cv2.imwrite(str(debug_path / "01_resized.jpg"), image)

            image = self._normalize_clahe_color(image)
            cv2.imwrite(str(debug_path / "02_normalized_final.jpg"), image)

        logger.info(f"Debug images saved to {debug_path}/")
        return image

    # ================================================================
    # PHOTO-SPECIFIC OPERATIONS
    # ================================================================

    @staticmethod
    def _normalize_clahe_color(image: np.ndarray) -> np.ndarray:
        """
        CLAHE on L channel in LAB space — improves contrast without color shift.
        Used for photos only (face detection benefits from better contrast).
        """
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        l_channel, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        l_channel = clahe.apply(l_channel)
        lab = cv2.merge([l_channel, a, b])
        return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)

    # ================================================================
    # DOCUMENT-SPECIFIC OPERATIONS
    # ================================================================

    @staticmethod
    def _deskew_hough(image: np.ndarray) -> tuple[np.ndarray, float]:
        """
        Straighten a rotated document using Hough Line Transform.

        From the notebook — more robust than minAreaRect because:
        - Canny edge detection finds actual document boundaries
        - Hough transform detects real straight lines (text rows, borders)
        - Median angle is robust to outlier lines
        - minAreaRect just fits a box around all dark pixels, which can
          be fooled by noise patterns or background objects

        Returns:
            Tuple of (straightened_image, rotation_angle_in_degrees).
        """
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()

        # Canny edge detection — finds document borders and text lines
        edges = cv2.Canny(gray, 50, 150, apertureSize=3)

        # Hough Line Transform — finds straight lines in the edge map
        lines = cv2.HoughLines(edges, 1, np.pi / 180, 200)

        # Collect angles from detected lines
        angles = []
        if lines is not None:
            for rho, theta in lines[:, 0]:
                angle = np.degrees(theta) - 90
                if -45 < angle < 45:  # Filter extreme angles
                    angles.append(angle)

        if len(angles) == 0:
            logger.debug("No lines detected for deskewing")
            return image, 0.0

        # Median is robust to outlier lines (e.g., diagonal text, borders)
        median_angle = float(np.median(angles))

        if abs(median_angle) < 0.5:
            logger.debug(f"Skew angle {median_angle:.2f}° is negligible")
            return image, 0.0

        if abs(median_angle) > 15:
            logger.debug(f"Skew angle {median_angle:.2f}° too large, skipping")
            return image, 0.0

        logger.debug(f"Deskewing by {median_angle:.1f}° (Hough, {len(angles)} lines)")
        h, w = image.shape[:2]
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, median_angle, 1.0)
        rotated = cv2.warpAffine(
            image, M, (w, h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REPLICATE,
        )
        return rotated, median_angle

    @staticmethod
    def _binarize_adaptive(image: np.ndarray) -> np.ndarray:
        """
        Binarize document using CLAHE + Adaptive Gaussian Thresholding.

        From the notebook — chosen over Otsu's method because:
        - Otsu assumes uniform lighting → fails with shadows/glare
        - Adaptive computes threshold locally per pixel region
        - Handles uneven illumination from phone cameras
        - CLAHE first boosts local contrast → thresholding is more accurate

        Parameters (tuned on MIDV-500):
        - CLAHE: clipLimit=2.0, tileGridSize=8x8
        - Threshold: blockSize=25 (large = gentle), C=10 (not too aggressive)
        - Gaussian weighting gives smoother transitions than mean

        Returns:
            Binary (black & white) image ready for OCR.
        """
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            gray = image.copy()

        # CLAHE before thresholding — enhances local contrast
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(gray)

        # Adaptive Gaussian Thresholding
        binary = cv2.adaptiveThreshold(
            enhanced,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            blockSize=25,   # Large block = gentle, stable thresholds
            C=10,           # Moderate constant = less aggressive
        )
        return binary

    @staticmethod
    def _morphological_cleanup(binary: np.ndarray) -> np.ndarray:
        """
        Gentle morphological cleanup on binarized images.

        From the notebook — two-pass with minimal kernel:
        1. CLOSE: fills small black holes in white regions (salt noise)
        2. OPEN: removes small white specks in black regions (pepper noise)

        Kernel 2x2 with 1 iteration is deliberately minimal.
        Larger kernels or more iterations destroy thin text strokes
        (the notebook showed 97% text loss with aggressive settings).
        """
        kernel = np.ones((2, 2), np.uint8)
        cleaned = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel, iterations=1)
        cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kernel, iterations=1)
        return cleaned

    # ================================================================
    # SHARED OPERATIONS
    # ================================================================

    @staticmethod
    def _validate_input(image: np.ndarray) -> None:
        """Validate that the input is a usable image."""
        if image is None:
            raise ValueError("Image is None — file may not exist or decoding failed")
        if not isinstance(image, np.ndarray):
            raise ValueError(f"Expected numpy array, got {type(image)}")
        if image.size == 0:
            raise ValueError("Empty image array")
        if len(image.shape) < 2:
            raise ValueError(f"Invalid dimensions: {image.shape}")

    @staticmethod
    def _correct_orientation(image: np.ndarray, doc_type: str = "") -> tuple[np.ndarray, bool]:
        """
        Rotate portrait-oriented documents to landscape.
        ID cards and driver's licenses are landscape; passports are portrait — skip rotation.
        """
        h, w = image.shape[:2]
        if h > w * 1.3 and "passeport" not in doc_type.lower():
            logger.debug(f"Portrait document ({w}x{h}), rotating 90° CW")
            return cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE), True
        return image, False

    @staticmethod
    def _resize(image: np.ndarray, target_size: tuple[int, int]) -> np.ndarray:
        """Resize with aspect ratio preservation using white letterboxing."""
        h, w = image.shape[:2]
        target_w, target_h = target_size

        scale = min(target_w / w, target_h / h)
        new_w, new_h = int(w * scale), int(h * scale)

        interpolation = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC
        resized = cv2.resize(image, (new_w, new_h), interpolation=interpolation)

        canvas = np.full((target_h, target_w, 3), 255, dtype=np.uint8)
        x_offset = (target_w - new_w) // 2
        y_offset = (target_h - new_h) // 2
        canvas[y_offset:y_offset + new_h, x_offset:x_offset + new_w] = resized
        return canvas

    @staticmethod
    def _apply_denoised_luminance(color_image: np.ndarray, denoised_gray: np.ndarray) -> np.ndarray:
        """
        Replace the luminance channel of a color image with a denoised version.

        This preserves the color information (needed for classification)
        while using the denoised grayscale for structural quality.
        """
        lab = cv2.cvtColor(color_image, cv2.COLOR_BGR2LAB)
        _, a, b = cv2.split(lab)
        merged = cv2.merge([denoised_gray, a, b])
        return cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)
