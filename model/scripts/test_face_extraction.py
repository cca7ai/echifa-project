"""
Test script for Face Extraction from identity documents.

Usage:
    cd echifa/model
    python scripts/test_face_extraction.py --image path/to/document.jpg
    python scripts/test_face_extraction.py --image doc1.jpg doc2.jpg --aligned
"""

import sys
import time
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
from app.core.face_extraction import FaceExtractor


def main():
    parser = argparse.ArgumentParser(description="Test face extraction from documents")
    parser.add_argument("--image", type=str, nargs="+", required=True, help="Image path(s)")
    parser.add_argument("--aligned", action="store_true", help="Extract aligned faces (160x160)")
    args = parser.parse_args()

    print("Loading FaceExtractor (MTCNN Sensitive)...")
    extractor = FaceExtractor()
    print("✓ Ready\n")

    for img_path in args.image:
        print(f"{'='*50}")
        print(f"  Image: {img_path}")
        print(f"{'='*50}")

        image = cv2.imread(img_path)
        if image is None:
            print(f"  ❌ Could not load\n")
            continue

        t0 = time.time()
        if args.aligned:
            result = extractor.extract_aligned(image)
        else:
            result = extractor.extract(image)
        elapsed = (time.time() - t0) * 1000

        print(f"  Time: {elapsed:.0f}ms")
        print(f"  Face detected: {result.face_detected}")
        print(f"  Confidence: {result.confidence:.3f}")
        print(f"  Faces found: {result.num_faces_found}")

        if result.face_detected:
            h, w = result.face_crop.shape[:2]
            print(f"  Crop size: {w}x{h}px")
            print(f"  Bbox: {result.bbox}")

            # Save the crop
            output_name = Path(img_path).stem + "_face.jpg"
            cv2.imwrite(output_name, result.face_crop)
            print(f"  Saved: {output_name}")
        else:
            print(f"  ⚠ No face found on document")

        print()


if __name__ == "__main__":
    main()
