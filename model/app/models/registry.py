"""
Model Registry — Centralized Model Loading.

Handles loading, caching, and serving ML models at application startup.

Why a registry?
- Models are expensive to load (seconds + GBs of RAM/VRAM)
- Must be loaded ONCE at startup and shared across requests
- Provides a single point of control for model versions
- Makes it easy to swap models without changing business logic

Loading strategy:
- All models loaded during FastAPI lifespan startup
- Stored in app.state.model_registry (shared across workers)
- Registry stores full component instances (not raw model tensors)
  so the pipeline can reuse them without re-loading on every request
"""

from pathlib import Path
from typing import Any

from loguru import logger

from app.config import settings


class ModelRegistry:
    """
    Central registry for all ML models used in the pipeline.

    Stores fully-initialized component instances keyed by name:
    - "face_detector"        → FaceDetector  (MTCNN)
    - "document_classifier"  → DocumentClassifier (EfficientNet)
    - "ocr_engine"           → OCREngine (EasyOCR)
    - "face_matcher"         → FaceMatcher (ArcFace / InsightFace)
    - "face_extractor"       → FaceExtractor (MTCNN — document variant)

    The pipeline retrieves these with registry.get(name) and reuses them
    across all requests, avoiding per-request model loading overhead.
    """

    def __init__(self):
        self._models: dict[str, Any] = {}
        self._loaded: bool = False
        self._weights_path = Path(settings.MODEL_WEIGHTS_PATH)

    async def load_all(self):
        """
        Load all models at startup.

        Called from FastAPI lifespan context manager.
        Each model is wrapped in try/except so one failure
        doesn't prevent the entire service from starting.
        """
        logger.info("Loading ML models...")

        # --- Face Detector (MTCNN) ---
        try:
            self._load_face_detector()
        except Exception as e:
            logger.error(f"Failed to load face detector: {e}")
            self._models["face_detector"] = None

        # --- Document Classifier (EfficientNet) ---
        try:
            self._load_document_classifier()
        except Exception as e:
            logger.error(f"Failed to load document classifier: {e}")
            self._models["document_classifier"] = None

        # --- OCR Engine (EasyOCR) ---
        try:
            self._load_ocr_engine()
        except Exception as e:
            logger.error(f"Failed to load OCR engine: {e}")
            self._models["ocr_engine"] = None

        # --- Face Matcher (ArcFace via InsightFace) ---
        try:
            self._load_face_matcher()
        except Exception as e:
            logger.error(f"Failed to load face matcher: {e}")
            self._models["face_matcher"] = None

        # --- Face Extractor (MTCNN — document variant) ---
        try:
            self._load_face_extractor()
        except Exception as e:
            logger.error(f"Failed to load face extractor: {e}")
            self._models["face_extractor"] = None

        self._loaded = True

        loaded_names = [k for k, v in self._models.items() if v is not None]
        failed_names = [k for k, v in self._models.items() if v is None]

        logger.info(
            f"Model registry ready — "
            f"{len(loaded_names)}/{len(self._models)} models loaded"
        )
        if loaded_names:
            logger.info(f"  ✓ Loaded:  {', '.join(loaded_names)}")
        if failed_names:
            logger.warning(f"  ✗ Failed:  {', '.join(failed_names)}")

    def get(self, model_name: str) -> Any:
        """
        Retrieve a loaded model/component by name.

        Args:
            model_name: Key identifying the model.

        Returns:
            The loaded component object, or None if not found / failed to load.
        """
        if model_name not in self._models:
            logger.warning(f"Model '{model_name}' not in registry")
            return None
        return self._models[model_name]

    def is_ready(self) -> bool:
        """Check if all models have been loaded (even if some failed)."""
        return self._loaded

    def status(self) -> dict[str, bool]:
        """Return a dict of model_name → is_loaded for health checks."""
        return {k: v is not None for k, v in self._models.items()}

    # ------------------------------------------------------------------ #
    # PRIVATE LOADERS                                                      #
    # ------------------------------------------------------------------ #

    def _load_face_detector(self):
        """Load FaceDetector component (wraps MTCNN from facenet-pytorch)."""
        logger.info("Loading MTCNN face detector...")
        from app.core.face_detection import FaceDetector
        self._models["face_detector"] = FaceDetector()
        logger.info("MTCNN face detector loaded")

    def _load_document_classifier(self):
        """Load DocumentClassifier component (EfficientNet via timm)."""
        logger.info("Loading document classifier (EfficientNet)...")
        from app.core.document_classifier import DocumentClassifier
        self._models["document_classifier"] = DocumentClassifier(
            weights_dir=str(self._weights_path)
        )
        logger.info("Document classifier loaded")

    def _load_ocr_engine(self):
        """Load OCREngine component (EasyOCR — fr+en and ar+en readers)."""
        logger.info("Loading OCR engine (EasyOCR)...")
        from app.core.ocr_engine import OCREngine
        self._models["ocr_engine"] = OCREngine()
        logger.info("EasyOCR loaded")

    def _load_face_matcher(self):
        """Load FaceMatcher component (ArcFace via InsightFace buffalo_l)."""
        logger.info("Loading face matcher (ArcFace / InsightFace)...")
        from app.core.face_matching import FaceMatcher
        self._models["face_matcher"] = FaceMatcher()
        logger.info("Face matcher loaded")

    def _load_face_extractor(self):
        """Load FaceExtractor component (MTCNN — tuned for document photos)."""
        logger.info("Loading face extractor (document MTCNN)...")
        from app.core.face_extraction import FaceExtractor
        self._models["face_extractor"] = FaceExtractor()
        logger.info("Face extractor loaded")