"""
Test script for Face Matching (ArcFace).

Usage:
    cd echifa/model

    # Compare two face images
    python scripts/test_face_matching.py --face_a selfie.jpg --face_b document_face.jpg

    # Three-way comparison (selfie, document, CNAS)
    python scripts/test_face_matching.py --face_a selfie.jpg --face_b doc.jpg --face_c cnas.jpg

    # Compare all faces in a folder (all pairs)
    python scripts/test_face_matching.py --folder faces/
"""

import sys
import time
import argparse
import itertools
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
import numpy as np
from app.core.face_matching import FaceMatcher
from app.core.face_extraction import FaceExtractor


def load_face(image_path, extractor):
    """Load image and extract face crop."""
    img = cv2.imread(image_path)
    if img is None:
        print(f"  ❌ Could not load: {image_path}")
        return None, None

    result = extractor.extract(img)
    if result.face_detected:
        return result.face_crop, img
    else:
        print(f"  ⚠ No face detected in {image_path}, using full image")
        resized = cv2.resize(img, (160, 160))
        return resized, img


def main():
    parser = argparse.ArgumentParser(description="Test face matching")
    parser.add_argument("--face_a", type=str, help="First image (selfie)")
    parser.add_argument("--face_b", type=str, help="Second image (document)")
    parser.add_argument("--face_c", type=str, help="Third image (CNAS photo, optional)")
    parser.add_argument("--folder", type=str, help="Folder of images to compare all pairs")
    args = parser.parse_args()

    print("Loading models...")
    extractor = FaceExtractor()
    matcher = FaceMatcher()
    print("✓ Ready\n")

    if args.folder:
        # Compare all pairs in folder
        folder = Path(args.folder)
        images = sorted([
            str(f) for f in folder.iterdir()
            if f.suffix.lower() in {'.jpg', '.jpeg', '.png', '.tif', '.tiff'}
        ])

        if len(images) < 2:
            print(f"Need at least 2 images in {folder}")
            return

        print(f"Found {len(images)} images, comparing all pairs...\n")

        faces = {}
        for img_path in images:
            crop, _ = load_face(img_path, extractor)
            if crop is not None:
                faces[Path(img_path).name] = crop

        print(f"\n{'='*60}")
        print(f"  PAIRWISE COMPARISON — {len(faces)} faces")
        print(f"{'='*60}")
        print(f"\n  {'Image A':20s} {'Image B':20s} {'Score':>7s} {'Match':>7s}")
        print(f"  {'-'*20} {'-'*20} {'-'*7} {'-'*7}")

        for (name_a, crop_a), (name_b, crop_b) in itertools.combinations(faces.items(), 2):
            result = matcher.compare(crop_a, crop_b)
            icon = "✓" if result.is_match else "✗"
            print(f"  {name_a:20s} {name_b:20s} {result.score:>6.3f} {icon}")

    elif args.face_a and args.face_b:
        # Pairwise or three-way comparison
        crop_a, img_a = load_face(args.face_a, extractor)
        crop_b, img_b = load_face(args.face_b, extractor)

        if crop_a is None or crop_b is None:
            print("Could not extract faces from both images")
            return

        if args.face_c:
            # Three-way
            crop_c, img_c = load_face(args.face_c, extractor)

            t0 = time.time()
            result = matcher.compare_three_way(crop_a, crop_b, crop_c)
            elapsed = (time.time() - t0) * 1000

            print(f"{'='*50}")
            print(f"  THREE-WAY COMPARISON")
            print(f"{'='*50}")
            print(f"  Time: {elapsed:.0f}ms\n")

            print(f"  Selfie vs Document:  {result.selfie_vs_document.score:.3f} "
                  f"{'✓ match' if result.selfie_vs_document.is_match else '✗ no match'}")
            if result.selfie_vs_cnas:
                print(f"  Selfie vs CNAS:      {result.selfie_vs_cnas.score:.3f} "
                      f"{'✓ match' if result.selfie_vs_cnas.is_match else '✗ no match'}")
            if result.document_vs_cnas:
                print(f"  Document vs CNAS:    {result.document_vs_cnas.score:.3f} "
                      f"{'✓ match' if result.document_vs_cnas.is_match else '✗ no match'}")

            print(f"\n  Overall score:  {result.overall_score:.3f}")
            print(f"  Overall match:  {'✓ SAME PERSON' if result.overall_match else '✗ DIFFERENT PEOPLE'}")

        else:
            # Pairwise
            t0 = time.time()
            result = matcher.compare(crop_a, crop_b)
            elapsed = (time.time() - t0) * 1000

            print(f"{'='*50}")
            print(f"  PAIRWISE COMPARISON")
            print(f"{'='*50}")
            print(f"  Face A: {args.face_a}")
            print(f"  Face B: {args.face_b}")
            print(f"  Time:   {elapsed:.0f}ms")
            print(f"  Score:  {result.score:.3f}")
            print(f"  Match:  {'✓ SAME PERSON' if result.is_match else '✗ DIFFERENT PEOPLE'}")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()