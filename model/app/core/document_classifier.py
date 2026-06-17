"""
Document Classification — Production Inference.

Loads the best model exported by training/train_classifier.py
and classifies identity documents into 4 categories:
- carte_identite
- passeport
- permis_conduire
- autre

The model name and config are read from weights/classifier_config.json,
so this code automatically adapts to whichever model won the comparison.

Usage in the pipeline:
    classifier = DocumentClassifier(weights_dir="./weights")
    result = classifier.classify(preprocessed_image)
    # result.predicted_type = "carte_identite"
    # result.confidence = 0.97
"""

import json
from pathlib import Path

import cv2
import numpy as np
import torch
import timm
from loguru import logger

from app.api.schemas.responses import ClassificationResult


# Default class names (also stored in config file)
DEFAULT_CLASS_NAMES = ["carte_identite", "passeport", "permis_conduire", "autre"]


class DocumentClassifier:
    """
    Classifies identity document images using a fine-tuned model.

    Loads configuration and weights from the weights directory:
    - classifier_config.json → which model architecture, class names
    - best_classifier.pth → trained weights

    These files are produced by training/train_classifier.py.
    """

    def __init__(self, weights_dir: str = "./weights", device: str | None = None):
        """
        Initialize the classifier.

        Args:
            weights_dir: Directory containing best_classifier.pth and classifier_config.json.
            device: 'cuda' or 'cpu'. None = auto-detect.
        """
        self.weights_dir = Path(weights_dir)
        self.device = torch.device(
            device if device else ("cuda" if torch.cuda.is_available() else "cpu")
        )
        self.model = None
        self.class_names = DEFAULT_CLASS_NAMES
        self.input_size = 224

        self._load_model()

    def _load_model(self):
        """Load model architecture and weights from disk."""
        config_path = self.weights_dir / "classifier_config.json"
        weights_path = self.weights_dir / "best_classifier.pth"

        # Load config
        if config_path.exists():
            with open(config_path) as f:
                config = json.load(f)
            self.class_names = config.get("class_names", DEFAULT_CLASS_NAMES)
            self.input_size = config.get("input_size", 224)
            timm_name = config.get("timm_name", "efficientnet_b0")
            num_classes = config.get("num_classes", len(self.class_names))
            logger.info(f"Loaded classifier config: {timm_name}, {num_classes} classes")
        else:
            logger.warning(f"No config found at {config_path}, using defaults (efficientnet_b0)")
            timm_name = "efficientnet_b0"
            num_classes = len(self.class_names)

        # Create model architecture
        self.model = timm.create_model(timm_name, pretrained=False, num_classes=num_classes)

        # Load trained weights
        if weights_path.exists():
            state_dict = torch.load(weights_path, map_location=self.device, weights_only=True)
            self.model.load_state_dict(state_dict)
            logger.info(f"Loaded classifier weights from {weights_path}")
        else:
            logger.warning(
                f"No weights found at {weights_path}. "
                f"Run training/train_classifier.py first. Using random weights."
            )

        self.model = self.model.to(self.device)
        self.model.eval()

    @torch.no_grad()
    def classify(self, image: np.ndarray) -> ClassificationResult:
        """
        Classify a document image.

        Args:
            image: Preprocessed document image (BGR numpy array from OpenCV).

        Returns:
            ClassificationResult with predicted_type, confidence, and matches_declared.
        """
        try:
            tensor = self._prepare_input(image)
            output = self.model(tensor)

            probabilities = torch.softmax(output, dim=1)
            confidence, predicted_idx = torch.max(probabilities, dim=1)

            predicted_type = self.class_names[predicted_idx.item()]
            conf = float(confidence.item())

            logger.debug(
                f"Document classified as '{predicted_type}' "
                f"with confidence {conf:.3f}"
            )

            return ClassificationResult(
                predicted_type=predicted_type,
                confidence=conf,
                matches_declared=True,  # Set by pipeline after comparison
            )

        except Exception as e:
            logger.error(f"Classification failed: {e}")
            return ClassificationResult(
                predicted_type="unknown",
                confidence=0.0,
                matches_declared=False,
            )

    @torch.no_grad()
    def classify_with_details(self, image: np.ndarray) -> dict:
        """
        Classify with full probability distribution (useful for debugging).

        Returns a dict with all class probabilities, not just the top one.
        """
        tensor = self._prepare_input(image)
        output = self.model(tensor)
        probabilities = torch.softmax(output, dim=1).cpu().numpy()[0]

        results = {
            "predicted_type": self.class_names[int(np.argmax(probabilities))],
            "confidence": float(np.max(probabilities)),
            "all_probabilities": {
                name: float(prob)
                for name, prob in zip(self.class_names, probabilities)
            },
        }
        return results

    def _prepare_input(self, image: np.ndarray) -> torch.Tensor:
        """
        Convert a BGR OpenCV image to a normalized tensor for the model.

        Applies the same normalization as training (ImageNet mean/std).
        """
        # Resize
        resized = cv2.resize(image, (self.input_size, self.input_size), interpolation=cv2.INTER_AREA)

        # BGR → RGB → float32 → normalize
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)
        tensor = rgb.astype(np.float32) / 255.0

        mean = np.array([0.485, 0.456, 0.406])
        std = np.array([0.229, 0.224, 0.225])
        tensor = (tensor - mean) / std

        # HWC → CHW → add batch dim
        tensor = np.transpose(tensor, (2, 0, 1))
        tensor = np.expand_dims(tensor, axis=0)

        return torch.from_numpy(tensor).float().to(self.device)
