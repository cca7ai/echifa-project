"""
OCR Engine Module — EasyOCR implementation.

Chosen after benchmark on annotated passport dataset:
- EasyOCR: 96.8% field accuracy (winner)
- Tesseract: 76.9% field accuracy
- PaddleOCR: not evaluated (version incompatibility)

EasyOCR handles bilingual documents (French + Arabic) via two passes:
- Pass 1: French + English (Latin characters)
- Pass 2: Arabic + English (Arabic script)
Results are merged into a single text output.

Note: Arabic is only compatible with English in EasyOCR,
not with French — hence the two separate readers.
"""

import cv2
import numpy as np
from loguru import logger


class OCREngine:
    """
    Extracts text from identity document images using EasyOCR.

    Initialized once at startup (model loading is expensive ~2-3s).
    Shared across all requests via the model registry or direct init.

    Usage:
        engine = OCREngine()
        text = engine.extract_text(image, doc_type="carte_identite")
    """

    def __init__(self):
        """Load EasyOCR readers. Called once at startup."""
        import easyocr
        import torch

        gpu = torch.cuda.is_available()
        device = "GPU" if gpu else "CPU"
        logger.info(f"Loading EasyOCR readers on {device}...")

        self.reader_fr = easyocr.Reader(['fr', 'en'], gpu=gpu)
        self.reader_ar = easyocr.Reader(['ar', 'en'], gpu=gpu)

        logger.info("EasyOCR readers loaded (fr+en, ar+en)")

    def extract_text(self, image: np.ndarray, doc_type: str = "carte_identite") -> str:
        """
        Extract all text from a document image.

        Runs two OCR passes for bilingual support:
        1. French + English (main pass)
        2. Arabic + English (supplementary pass)

        Args:
            image: Preprocessed document image (BGR or grayscale).
                   For best results, pass the binary_image from PreprocessingResult.
            doc_type: Document type (used for future per-type optimization).

        Returns:
            Raw extracted text as a single string.
        """
        try:
            # Convert grayscale/binary to BGR if needed (EasyOCR expects color or gray)
            if len(image.shape) == 2:
                rgb = cv2.cvtColor(image, cv2.COLOR_GRAY2RGB)
            else:
                rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

            # Pass 1: French + English
            results_fr = self.reader_fr.readtext(rgb, detail=0, paragraph=True)
            text_fr = ' '.join(results_fr).strip()

            # Pass 2: Arabic + English
            results_ar = self.reader_ar.readtext(rgb, detail=0, paragraph=True)
            text_ar = ' '.join(results_ar).strip()

            # Merge: French first, then Arabic additions
            combined = text_fr
            if text_ar and text_ar not in text_fr:
                combined = f"{text_fr} {text_ar}"

            result = combined.strip()
            logger.debug(f"OCR extracted {len(result)} chars from {doc_type}")
            return result

        except Exception as e:
            logger.error(f"OCR extraction failed: {e}")
            return ""

    def extract_text_detailed(self, image: np.ndarray) -> list[dict]:
        """
        Extract text with bounding boxes and confidence scores.

        Useful for debugging and for future NER that needs text positions.

        Returns:
            List of dicts: [{"text": "BENALI", "bbox": [[x1,y1],...], "confidence": 0.98}, ...]
        """
        try:
            if len(image.shape) == 2:
                rgb = cv2.cvtColor(image, cv2.COLOR_GRAY2RGB)
            else:
                rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)

            # French pass with full details
            results_fr = self.reader_fr.readtext(rgb, detail=1)
            # Arabic pass with full details
            results_ar = self.reader_ar.readtext(rgb, detail=1)

            detections = []
            for bbox, text, conf in results_fr:
                detections.append({
                    "text": text,
                    "bbox": bbox,
                    "confidence": float(conf),
                    "language": "fr",
                })
            for bbox, text, conf in results_ar:
                detections.append({
                    "text": text,
                    "bbox": bbox,
                    "confidence": float(conf),
                    "language": "ar",
                })

            return detections

        except Exception as e:
            logger.error(f"Detailed OCR failed: {e}")
            return []