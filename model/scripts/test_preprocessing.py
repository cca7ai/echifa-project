"""
Test script for the enhanced Preprocessing module.

Usage:
    cd echifa/model
    python scripts/test_preprocessing.py --photo path/to/photo.jpg
    python scripts/test_preprocessing.py --document path/to/carte_identite.jpg
    python scripts/test_preprocessing.py --photo photo.jpg --document carte.jpg
"""

import sys
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import cv2
from app.core.preprocessing import ImagePreprocessor


def print_separator(title: str):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}\n")


def test_photo(image_path: str, output_dir: str):
    print_separator(f"PHOTO mode: {image_path}")
    image = cv2.imread(image_path)
    if image is None:
        print(f"❌ Could not load: {image_path}")
        return

    preprocessor = ImagePreprocessor()

    # Quality check
    report = preprocessor.assess_quality(image)
    print(f"  Brightness:  {report.brightness:.1f}/255  {'✓' if 40 < report.brightness < 220 else '⚠'}")
    print(f"  Contrast:    {report.contrast:.1f}        {'✓' if report.contrast > 30 else '⚠'}")
    print(f"  Sharpness:   {report.sharpness:.1f}       {'✓' if report.sharpness > 30 else '⚠'}")
    print(f"  Overall:     {'✓ OK' if report.is_acceptable else '⚠ ISSUES'}")
    for issue in report.issues:
        print(f"    ⚠ {issue}")

    # Process with debug output
    preprocessor.process_with_debug(image, is_document=False, output_dir=f"{output_dir}/photo")

    # Also run process_photo to show the result object
    result = preprocessor.process_photo(image)
    print(f"\n  Input:  {result.original_size[0]}x{result.original_size[1]}")
    print(f"  Output: {result.output_size[0]}x{result.output_size[1]}")
    print(f"\n  Debug images → {output_dir}/photo/")


def test_document(image_path: str, output_dir: str):
    print_separator(f"DOCUMENT mode: {image_path}")
    image = cv2.imread(image_path)
    if image is None:
        print(f"❌ Could not load: {image_path}")
        return

    preprocessor = ImagePreprocessor()

    # Quality check
    report = preprocessor.assess_quality(image)
    print(f"  Brightness:  {report.brightness:.1f}/255")
    print(f"  Contrast:    {report.contrast:.1f}")
    print(f"  Sharpness:   {report.sharpness:.1f}")
    print(f"  Overall:     {'✓ OK' if report.is_acceptable else '⚠ ISSUES'}")

    # Process with debug output
    preprocessor.process_with_debug(image, is_document=True, output_dir=f"{output_dir}/document")

    # Run process_document to show the result object
    result = preprocessor.process_document(image)
    print(f"\n  Input:  {result.original_size[0]}x{result.original_size[1]}")
    print(f"  Output: {result.output_size[0]}x{result.output_size[1]}")
    print(f"  Deskew angle:     {result.rotation_angle:.2f}°")
    print(f"  Orientation fix:  {'yes' if result.was_orientation_corrected else 'no'}")
    print(f"  Binary image:     {'✓ generated' if result.binary_image is not None else '✗ missing'}")

    # Save binary separately for inspection
    if result.binary_image is not None:
        out = Path(f"{output_dir}/document")
        out.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(out / "07_binary_for_ocr.jpg"), result.binary_image)
        print(f"  Binary saved:     {out}/07_binary_for_ocr.jpg")

    print(f"\n  Debug images → {output_dir}/document/")


def main():
    parser = argparse.ArgumentParser(description="Test E-Chifa preprocessing pipeline")
    parser.add_argument("--photo", type=str, help="Path to portrait photo")
    parser.add_argument("--document", type=str, help="Path to identity document")
    parser.add_argument("--output", type=str, default="./debug_output", help="Output dir")

    args = parser.parse_args()

    if not args.photo and not args.document:
        parser.print_help()
        print("\n⚠ Provide at least --photo or --document")
        sys.exit(1)

    if args.photo:
        test_photo(args.photo, args.output)
    if args.document:
        test_document(args.document, args.output)

    print_separator("DONE — open debug_output/ to inspect results")


if __name__ == "__main__":
    main()
