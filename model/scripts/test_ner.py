"""
Test script for NER Extractor (Combined v2).

Usage:
    cd echifa/model
    python scripts/test_ner.py --image path/to/document.jpg
    python scripts/test_ner.py --image carte.jpg passeport.jpg
"""

import sys
import time
import json
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
import numpy as np
from app.core.preprocessing import ImagePreprocessor
from app.core.ocr_engine import OCREngine
from app.core.ner_extractor import NERExtractor


def main():
    parser = argparse.ArgumentParser(description="Test NER on document images")
    parser.add_argument("--image", type=str, nargs="+", required=True, help="Image path(s)")
    args = parser.parse_args()

    print("Loading models (first run downloads EasyOCR models)...")
    preprocessor = ImagePreprocessor()
    ocr = OCREngine()
    ner = NERExtractor()
    print("✓ Ready\n")

    for img_path in args.image:
        print(f"{'='*60}")
        print(f"  Image: {img_path}")
        print(f"{'='*60}")

        image = cv2.imread(img_path)
        if image is None:
            print(f"  ❌ Could not load\n")
            continue

        # Step 1: Preprocess
        result = preprocessor.process_document(image)
        print(f"  Preprocessed: {result.original_size} → {result.output_size}")

        # Step 2: OCR (text + detailed detections)
        t0 = time.time()
        raw_text = ocr.extract_text(result.image)
        detections = ocr.extract_text_detailed(result.image)
        ocr_time = (time.time() - t0) * 1000

        # Add y_pct to detections
        img_h = result.image.shape[0]
        for det in detections:
            y_center = np.mean([p[1] for p in det["bbox"]])
            det["y_pct"] = y_center / img_h * 100

        print(f"  OCR: {len(raw_text)} chars, {len(detections)} detections, {ocr_time:.0f}ms")

        # Step 3: NER (Combined v2)
        t0 = time.time()
        if detections:
            extracted = ner.extract_with_detections(raw_text, detections, img_h)
        else:
            extracted = ner.extract(raw_text)
        ner_time = (time.time() - t0) * 1000

        print(f"  NER: {ner_time:.0f}ms")

        # Display as JSON
        output = {
            "nom": extracted.nom,
            "prenom": extracted.prenom,
            "date_naissance": extracted.date_naissance,
            "numero_identite": extracted.numero_identite,
            "nationalite": extracted.nationalite,
            "sexe": extracted.sexe,
            "date_expiration": extracted.date_expiration,
            "lieu_naissance": extracted.lieu_naissance,
        }
        # Remove None values
        output = {k: v for k, v in output.items() if v is not None}

        print(f"\n  Pipeline output:")
        print(f"  {json.dumps(output, indent=4, ensure_ascii=False)}")

        # Field summary
        filled = len(output)
        total = 8
        print(f"\n  Fields extracted: {filled}/{total}")
        for field, value in output.items():
            print(f"    ✓ {field:20s}: {value}")

        print()


if __name__ == "__main__":
    main()