"""
Test script for OCR Engine (EasyOCR).

Usage:
    cd echifa/model
    python scripts/test_ocr.py --image path/to/document.jpg
    python scripts/test_ocr.py --image carte.jpg passeport.jpg --detailed
"""

import sys
import argparse
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
from app.core.preprocessing import ImagePreprocessor
from app.core.ocr_engine import OCREngine


def main():
    parser = argparse.ArgumentParser(description="Test OCR on document images")
    parser.add_argument("--image", type=str, nargs="+", required=True, help="Image path(s)")
    parser.add_argument("--detailed", action="store_true", help="Show bounding boxes + confidence per word")
    args = parser.parse_args()

    print("Loading OCR engine (first run downloads models ~100MB)...")
    preprocessor = ImagePreprocessor()
    ocr = OCREngine()
    print("✓ Ready\n")

    for img_path in args.image:
        print(f"{'=' * 60}")
        print(f"  Image: {img_path}")
        print(f"{'=' * 60}")

        image = cv2.imread(img_path)
        if image is None:
            print(f"  ❌ Could not load\n")
            continue

        # Preprocess
        result = preprocessor.process_document(image)
        print(f"  Preprocessed: {result.original_size} → {result.output_size}")

        # OCR on color image
        t0 = time.time()
        text = ocr.extract_text(result.image)
        elapsed = (time.time() - t0) * 1000
        print(f"  OCR time: {elapsed:.0f}ms")
        print(f"  Characters extracted: {len(text)}")
        print(f"\n  --- Extracted Text ---")
        print(f"  {text[:500]}")
        if len(text) > 500:
            print(f"  ... ({len(text)} chars total)")

        # Also try on binary image
        if result.binary_image is not None:
            t0 = time.time()
            text_bin = ocr.extract_text(result.binary_image)
            elapsed_bin = (time.time() - t0) * 1000
            print(f"\n  --- Binary Image OCR ({elapsed_bin:.0f}ms, {len(text_bin)} chars) ---")
            print(f"  {text_bin[:500]}")

            # Compare
            better = "color" if len(text) >= len(text_bin) else "binary"
            print(f"\n  → Better input: {better} ({len(text)} vs {len(text_bin)} chars)")

        # Detailed mode
        if args.detailed:
            print(f"\n  --- Detailed Detections ---")
            detections = ocr.extract_text_detailed(result.image)
            for d in detections:
                print(f"    [{d['language']}] {d['confidence']:.0%} : {d['text']}")

        print()


if __name__ == "__main__":
    main()