"""
Test script for Document Classification.

Usage:
    cd echifa/model

    # Classify a single document
    python scripts/test_classification.py --image path/to/carte.jpg

    # Classify multiple images
    python scripts/test_classification.py --image carte.jpg passeport.jpg permis.jpg

    # Use custom weights directory
    python scripts/test_classification.py --image carte.jpg --weights ./weights
"""

import sys
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
from app.core.document_classifier import DocumentClassifier
from app.core.preprocessing import ImagePreprocessor


def main():
    parser = argparse.ArgumentParser(description="Test document classification")
    parser.add_argument("--image", type=str, nargs="+", required=True, help="Image path(s)")
    parser.add_argument("--weights", type=str, default="./weights", help="Weights directory")
    args = parser.parse_args()

    preprocessor = ImagePreprocessor()
    classifier = DocumentClassifier(weights_dir=args.weights)

    print(f"\n  Classes: {classifier.class_names}")
    print(f"  Model input size: {classifier.input_size}")
    print(f"  Device: {classifier.device}\n")

    for img_path in args.image:
        print(f"  {'─'*50}")
        print(f"  Image: {img_path}")

        image = cv2.imread(img_path)
        if image is None:
            print(f"  ❌ Could not load image")
            continue

        # Preprocess as document
        result = preprocessor.process_document(image)

        # Classify with full details
        details = classifier.classify_with_details(result.image)

        print(f"  Prediction: {details['predicted_type']}")
        print(f"  Confidence: {details['confidence']:.4f}")
        print(f"  All probabilities:")
        for cls, prob in sorted(details["all_probabilities"].items(), key=lambda x: -x[1]):
            bar = "█" * int(prob * 30)
            print(f"    {cls:20s}: {prob:.4f}  {bar}")

    print(f"\n  {'─'*50}\n")


if __name__ == "__main__":
    main()
