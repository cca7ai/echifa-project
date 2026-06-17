"""
Test script for the Face Detection module.

How to run:
    cd echifa/model
    python scripts/test_face_detection.py --image photo.jpg --document carte.jpg
    python scripts/test_face_detection.py --image photo.jpg --threshold 0.90

What it does:
    1. Loads MTCNN (first run downloads weights automatically ~2MB)
    2. Runs face detection on your image(s)
    3. Draws bounding boxes and landmarks on the image
    4. Extracts and saves the aligned face crop
    5. Saves everything to ./debug_output/face_detection/

After running, inspect:
    detection_result.jpg → your image with green boxes around faces
    face_crop.jpg → the extracted, aligned face (what goes to face matching)
    detection_report.txt → confidence scores and coordinates

Prerequisites:
    pip install facenet-pytorch torch opencv-python-headless loguru
"""

import sys
import argparse
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
import numpy as np
from app.core.face_detection import FaceDetector
from app.core.preprocessing import ImagePreprocessor


def print_separator(title: str):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}\n")


def test_face_detection(
    image_path: str,
    output_dir: str,
    threshold: float,
    preprocess: bool,
    is_document: bool = False,
):
    """Run face detection on a single image with full diagnostic output."""

    label = "document" if is_document else "photo"
    print_separator(f"Face Detection — {label}: {image_path}")

    # 1. Load image
    image = cv2.imread(image_path)
    if image is None:
        print(f"❌ Could not load: {image_path}")
        return

    h, w = image.shape[:2]
    print(f"✓ Loaded: {w}x{h} pixels")

    # 2. Optionally preprocess
    if preprocess:
        print(f"  Preprocessing ({label} mode)...")
        preprocessor = ImagePreprocessor()
        image = preprocessor.process(image, is_document=is_document)
        h2, w2 = image.shape[:2]
        print(f"  After preprocessing: {w2}x{h2}")

    # 3. Setup output directory
    out_path = Path(output_dir) / label
    out_path.mkdir(parents=True, exist_ok=True)

    # 4. Initialize detector
    print(f"\n  Loading MTCNN (threshold={threshold})...")
    start = time.time()
    detector = FaceDetector(
        confidence_threshold=threshold,
        min_face_size=40 if not is_document else 20,  # Smaller faces on documents
    )
    load_time = time.time() - start
    print(f"  MTCNN loaded in {load_time:.1f}s on {detector.device}")

    # 5. Run detection with visualization
    print(f"\n  Running detection...")
    start = time.time()
    result, annotated = detector.detect_with_visualization(
        image, output_path=str(out_path / "detection_result.jpg")
    )
    detect_time = (time.time() - start) * 1000
    print(f"  Detection time: {detect_time:.0f}ms")

    # 6. Print results
    print(f"\n--- Detection Result ---")
    print(f"  Face detected:  {'✓ YES' if result.face_detected else '✗ NO'}")
    print(f"  Confidence:     {result.confidence:.4f}")
    if result.bbox:
        x1, y1, x2, y2 = result.bbox
        face_w = x2 - x1
        face_h = y2 - y1
        print(f"  Bounding box:   [{x1:.0f}, {y1:.0f}, {x2:.0f}, {y2:.0f}]")
        print(f"  Face size:      {face_w:.0f}x{face_h:.0f} pixels")
        face_area_pct = (face_w * face_h) / (w * h) * 100
        print(f"  Face area:      {face_area_pct:.1f}% of image")

    # 7. Extract face crop
    if result.face_detected:
        print(f"\n  Extracting aligned face crop...")
        face_crop = detector.extract_face_crop(image, target_size=(160, 160), align=True)

        if face_crop is not None:
            cv2.imwrite(str(out_path / "face_crop_aligned.jpg"), face_crop)
            print(f"  ✓ Face crop saved: {out_path}/face_crop_aligned.jpg")
            print(f"    Size: {face_crop.shape[1]}x{face_crop.shape[0]}")
        else:
            print(f"  ⚠ Could not extract face crop")

        # Also save without alignment for comparison
        face_crop_raw = detector.extract_face_crop(image, target_size=(160, 160), align=False)
        if face_crop_raw is not None:
            cv2.imwrite(str(out_path / "face_crop_raw.jpg"), face_crop_raw)
            print(f"  ✓ Raw crop saved: {out_path}/face_crop_raw.jpg")

    # 8. Save report
    report_path = out_path / "detection_report.txt"
    with open(report_path, "w") as f:
        f.write(f"Image: {image_path}\n")
        f.write(f"Dimensions: {w}x{h}\n")
        f.write(f"Preprocessed: {preprocess}\n")
        f.write(f"Threshold: {threshold}\n")
        f.write(f"Detection time: {detect_time:.0f}ms\n")
        f.write(f"Face detected: {result.face_detected}\n")
        f.write(f"Confidence: {result.confidence:.4f}\n")
        if result.bbox:
            f.write(f"Bbox: {result.bbox}\n")

    print(f"\n  All outputs saved to {out_path}/")
    print(f"  ✓ detection_result.jpg  — image with bounding boxes")
    if result.face_detected:
        print(f"  ✓ face_crop_aligned.jpg — aligned face (for matching)")
        print(f"  ✓ face_crop_raw.jpg     — raw face crop (for comparison)")
    print(f"  ✓ detection_report.txt  — numeric results")

    return result


def test_combined(photo_path: str, document_path: str, output_dir: str, threshold: float):
    """
    Test face detection on both photo and document, 
    then compare the two face crops side by side.
    """
    print_separator("Combined Photo + Document Test")

    result_photo = test_face_detection(
        photo_path, output_dir, threshold, preprocess=True, is_document=False
    )
    result_doc = test_face_detection(
        document_path, output_dir, threshold, preprocess=True, is_document=True
    )

    # Create side-by-side comparison if both faces were detected
    photo_crop_path = Path(output_dir) / "photo" / "face_crop_aligned.jpg"
    doc_crop_path = Path(output_dir) / "document" / "face_crop_aligned.jpg"

    if photo_crop_path.exists() and doc_crop_path.exists():
        photo_crop = cv2.imread(str(photo_crop_path))
        doc_crop = cv2.imread(str(doc_crop_path))

        # Resize both to same height for comparison
        target_h = 200
        photo_crop = cv2.resize(photo_crop, (target_h, target_h))
        doc_crop = cv2.resize(doc_crop, (target_h, target_h))

        # Add labels
        labeled_photo = np.full((target_h + 40, target_h, 3), 255, dtype=np.uint8)
        labeled_photo[:target_h] = photo_crop
        cv2.putText(labeled_photo, "Photo", (10, target_h + 25),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)

        labeled_doc = np.full((target_h + 40, target_h, 3), 255, dtype=np.uint8)
        labeled_doc[:target_h] = doc_crop
        cv2.putText(labeled_doc, "Document", (10, target_h + 25),
                     cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 1)

        # Combine side by side with gap
        gap = np.full((target_h + 40, 20, 3), 255, dtype=np.uint8)
        comparison = np.hstack([labeled_photo, gap, labeled_doc])

        comparison_path = Path(output_dir) / "face_comparison.jpg"
        cv2.imwrite(str(comparison_path), comparison)
        print(f"\n✓ Side-by-side comparison saved: {comparison_path}")
        print(f"  → Open this to visually check if both faces match!")


def main():
    parser = argparse.ArgumentParser(
        description="Test E-Chifa face detection pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Test on a selfie
  python scripts/test_face_detection.py --image selfie.jpg

  # Test on both photo and document (creates comparison)
  python scripts/test_face_detection.py --image selfie.jpg --document carte.jpg

  # Lower threshold if faces aren't being detected
  python scripts/test_face_detection.py --image photo.jpg --threshold 0.85

  # Skip preprocessing (test raw image)
  python scripts/test_face_detection.py --image photo.jpg --no-preprocess
        """,
    )
    parser.add_argument("--image", type=str, required=True, help="Path to portrait photo")
    parser.add_argument("--document", type=str, help="Path to identity document (optional)")
    parser.add_argument(
        "--threshold", type=float, default=0.95,
        help="Detection confidence threshold (default: 0.95)",
    )
    parser.add_argument(
        "--no-preprocess", action="store_true",
        help="Skip preprocessing (test on raw image)",
    )
    parser.add_argument(
        "--output", type=str, default="./debug_output/face_detection",
        help="Output directory (default: ./debug_output/face_detection)",
    )

    args = parser.parse_args()

    if args.document:
        test_combined(args.image, args.document, args.output, args.threshold)
    else:
        test_face_detection(
            args.image, args.output, args.threshold,
            preprocess=not args.no_preprocess, is_document=False,
        )

    print_separator("DONE")


if __name__ == "__main__":
    main()
