"""
OCR Evaluation Script — compares OCR engines against your annotations.

Usage:
    cd echifa/model

    # Evaluate all engines on your annotated images
    python scripts/evaluate_ocr.py --annotations annotations/ --output ocr_results/

    # Evaluate a specific engine only
    python scripts/evaluate_ocr.py --annotations annotations/ --engine tesseract

Prerequisites:
    1. Run annotate_documents.py first to create annotations
    2. Install OCR engines: pip install pytesseract easyocr paddleocr
    3. Install tesseract binary: apt install tesseract-ocr tesseract-ocr-fra tesseract-ocr-ara
"""

import sys
import json
import time
import argparse
from pathlib import Path
from collections import defaultdict
from difflib import SequenceMatcher

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
import numpy as np


# ================================================================
# OCR ENGINES
# ================================================================

def init_tesseract():
    """Initialize Tesseract."""
    import pytesseract
    langs = pytesseract.get_languages()
    lang = 'fra+eng'
    if 'ara' in langs:
        lang = 'fra+eng+ara'
    print(f"  Tesseract lang: {lang}")
    return lang


def ocr_tesseract(image, lang='fra+eng'):
    """Tesseract OCR with preprocessing."""
    import pytesseract

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image

    # Upscale if small
    h, w = gray.shape[:2]
    if max(h, w) < 2000:
        scale = 2000 / max(h, w)
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)

    # CLAHE
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)

    config = '--oem 3 --psm 6'
    return pytesseract.image_to_string(enhanced, lang=lang, config=config).strip()


def ocr_easyocr(image, reader_fr=None, reader_ar=None):
    """EasyOCR with French+English and Arabic+English passes."""
    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    text_fr = ' '.join(reader_fr.readtext(rgb, detail=0, paragraph=True))
    text_ar = ' '.join(reader_ar.readtext(rgb, detail=0, paragraph=True))
    combined = text_fr
    if text_ar and text_ar not in text_fr:
        combined = f"{text_fr} {text_ar}"
    return combined.strip()


def ocr_paddleocr(image, paddle=None):
    """PaddleOCR."""
    results = paddle.ocr(image, cls=True)
    if results is None or results[0] is None:
        return ''
    texts = []
    for line in results[0]:
        if line and len(line) >= 2:
            text, conf = line[1]
            if conf > 0.3:
                texts.append(text)
    return ' '.join(texts).strip()


# ================================================================
# EVALUATION METRICS
# ================================================================

def field_accuracy(ocr_text, annotation_fields):
    """
    For each annotated field, check if it appears in the OCR output.
    Returns per-field scores and overall accuracy.
    """
    if not ocr_text or not annotation_fields:
        return 0.0, {}

    ocr_lower = ocr_text.lower().strip()
    field_scores = {}

    for field_name, expected_value in annotation_fields.items():
        if not expected_value or not isinstance(expected_value, str):
            continue
        if len(expected_value.strip()) < 2:
            continue

        expected_lower = expected_value.lower().strip()

        # Exact substring match
        if expected_lower in ocr_lower:
            field_scores[field_name] = 1.0
            continue

        # Fuzzy match — sliding window
        best = 0.0
        val_len = len(expected_lower)
        for i in range(max(1, len(ocr_lower) - val_len + 1)):
            window = ocr_lower[i:i + val_len + 2]  # Slight tolerance
            score = SequenceMatcher(None, expected_lower, window).ratio()
            best = max(best, score)
        field_scores[field_name] = best

    if not field_scores:
        return 0.0, {}

    overall = np.mean(list(field_scores.values()))
    return overall, field_scores


# ================================================================
# MAIN EVALUATION
# ================================================================

def main():
    parser = argparse.ArgumentParser(description="Evaluate OCR engines against annotations")
    parser.add_argument("--annotations", type=str, required=True, help="Annotations folder")
    parser.add_argument("--output", type=str, default="./ocr_results", help="Results output folder")
    parser.add_argument("--engine", type=str, default="all",
                        choices=["all", "tesseract", "easyocr", "paddleocr"],
                        help="Which engine to test")
    args = parser.parse_args()

    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Load annotations
    annotations_dir = Path(args.annotations)
    summary_path = annotations_dir / "summary.json"

    if summary_path.exists():
        with open(summary_path) as f:
            summary = json.load(f)
        annotations = summary.get("annotations", [])
    else:
        # Load individual JSON files
        annotations = []
        for json_file in sorted(annotations_dir.glob("*.json")):
            if json_file.name == "summary.json":
                continue
            with open(json_file) as f:
                annotations.append(json.load(f))

    annotations = [a for a in annotations if a.get("fields")]
    print(f"  Loaded {len(annotations)} annotations with fields")

    if not annotations:
        print("  ❌ No annotations found. Run annotate_documents.py first.")
        sys.exit(1)

    # Initialize engines
    engines = {}

    if args.engine in ("all", "tesseract"):
        lang = init_tesseract()
        engines["tesseract"] = lambda img: ocr_tesseract(img, lang)

    if args.engine in ("all", "easyocr"):
        import easyocr
        gpu = __import__('torch').cuda.is_available()
        reader_fr = easyocr.Reader(['fr', 'en'], gpu=gpu)
        reader_ar = easyocr.Reader(['ar', 'en'], gpu=gpu)
        engines["easyocr"] = lambda img: ocr_easyocr(img, reader_fr, reader_ar)

    if args.engine in ("all", "paddleocr"):
        from paddleocr import PaddleOCR
        paddle = PaddleOCR(use_angle_cls=True, lang='fr')
        engines["paddleocr"] = lambda img: ocr_paddleocr(img, paddle)

    print(f"  Engines: {list(engines.keys())}")

    # Run evaluation
    results = {name: [] for name in engines}

    for i, annot in enumerate(annotations):
        image_path = annot["image_path"]
        image = cv2.imread(image_path)

        if image is None:
            print(f"  ⚠ Could not load: {image_path}")
            continue

        gt_fields = annot["fields"]

        for engine_name, engine_fn in engines.items():
            try:
                start = time.time()
                ocr_text = engine_fn(image)
                elapsed = (time.time() - start) * 1000

                overall_acc, field_scores = field_accuracy(ocr_text, gt_fields)

                results[engine_name].append({
                    "image": annot["image"],
                    "doc_type": annot.get("document_type", "unknown"),
                    "overall_accuracy": overall_acc,
                    "field_scores": field_scores,
                    "time_ms": elapsed,
                    "chars_extracted": len(ocr_text),
                    "ocr_text_preview": ocr_text[:300],
                })
            except Exception as e:
                print(f"  ⚠ {engine_name} failed on {annot['image']}: {e}")

        if (i + 1) % 5 == 0:
            print(f"  Processed {i+1}/{len(annotations)}...")

    # Summary
    print(f"\n{'='*70}")
    print(f"  OCR EVALUATION RESULTS")
    print(f"{'='*70}")
    print(f"\n  {'Engine':<20s} {'Field Acc':>10s} {'Chars':>8s} {'Time':>10s}")
    print(f"  {'-'*20} {'-'*10} {'-'*8} {'-'*10}")

    all_summaries = {}
    for engine_name, engine_results in results.items():
        if not engine_results:
            continue
        avg_acc = np.mean([r["overall_accuracy"] for r in engine_results])
        avg_chars = np.mean([r["chars_extracted"] for r in engine_results])
        avg_time = np.mean([r["time_ms"] for r in engine_results])

        print(f"  {engine_name:<20s} {avg_acc:>9.1%} {avg_chars:>7.0f} {avg_time:>8.0f}ms")

        all_summaries[engine_name] = {
            "field_accuracy": float(avg_acc),
            "avg_chars": float(avg_chars),
            "avg_time_ms": float(avg_time),
        }

        # Per-field breakdown
        field_totals = defaultdict(list)
        for r in engine_results:
            for field, score in r["field_scores"].items():
                field_totals[field].append(score)

        print(f"\n    Per-field accuracy ({engine_name}):")
        for field, scores in sorted(field_totals.items()):
            avg = np.mean(scores)
            bar = '█' * int(avg * 20)
            print(f"      {field:20s}: {avg:.1%} {bar}")
        print()

    # Save results
    results_path = output_dir / "ocr_evaluation.json"
    with open(results_path, 'w', encoding='utf-8') as f:
        json.dump({
            "summary": all_summaries,
            "details": {k: v for k, v in results.items()},
        }, f, indent=2, ensure_ascii=False, default=str)

    print(f"\n  Results saved to {results_path}")
    print(f"  Use these results to choose the best engine for your pipeline.")


if __name__ == "__main__":
    main()
