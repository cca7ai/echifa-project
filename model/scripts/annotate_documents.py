"""
Simple Document Annotation Tool for E-Chifa.

Displays each image and prompts you to type the field values you see.
Saves annotations as JSON files ready for OCR evaluation and future DONUT fine-tuning.

Usage:
    # Annotate images from a folder
    python scripts/annotate_documents.py --input path/to/images --output annotations/

    # Annotate a single image
    python scripts/annotate_documents.py --input photo_carte.jpg --output annotations/

    # Resume annotation (skips already annotated images)
    python scripts/annotate_documents.py --input path/to/images --output annotations/ --resume

    # Quick mode (fewer fields)
    python scripts/annotate_documents.py --input path/to/images --output annotations/ --quick

What it does:
    1. Shows the image in a window
    2. Asks you to type each field value (or press Enter to skip)
    3. Saves a JSON file per image with your annotations
    4. At the end, shows a summary

Output format (per image):
    {
        "image": "01_alb_id_CA01_01.tif",
        "image_path": "/full/path/to/image.tif",
        "document_type": "id_card",
        "fields": {
            "nom": "SMITH",
            "prenom": "JOHN",
            "date_naissance": "15/05/1990",
            ...
        },
        "annotator_notes": "blurry photo, hard to read date"
    }
"""

import os
import sys
import json
import argparse
from pathlib import Path
from datetime import datetime

import cv2
import numpy as np


# ================================================================
# FIELD DEFINITIONS
# ================================================================

# Full field list — covers all identity document types
FIELDS_FULL = [
    ("nom",              "Nom / Last name (e.g., BENALI)"),
    ("prenom",           "Prénom / First name (e.g., Ahmed)"),
    ("date_naissance",   "Date de naissance (e.g., 15/05/1990)"),
    ("lieu_naissance",   "Lieu de naissance (e.g., Alger)"),
    ("numero",           "Numéro du document (e.g., 123456789)"),
    ("nationalite",      "Nationalité (e.g., Algérienne)"),
    ("sexe",             "Sexe (M/F)"),
    ("date_expiration",  "Date d'expiration (e.g., 15/05/2030)"),
    ("date_emission",    "Date d'émission (e.g., 15/05/2020)"),
    ("adresse",          "Adresse (if visible)"),
    ("nom_arabe",        "الاسم — Nom en arabe (if visible)"),
    ("prenom_arabe",     "الاسم الأول — Prénom en arabe (if visible)"),
]

# Quick mode — essential fields only
FIELDS_QUICK = [
    ("nom",              "Nom / Last name"),
    ("prenom",           "Prénom / First name"),
    ("date_naissance",   "Date de naissance"),
    ("numero",           "Numéro du document"),
    ("sexe",             "Sexe (M/F)"),
    ("date_expiration",  "Date d'expiration"),
]

IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp'}

DOC_TYPE_OPTIONS = {
    '1': 'id_card',
    '2': 'passport',
    '3': 'driver_license',
    '4': 'other',
}


# ================================================================
# ANNOTATION FUNCTIONS
# ================================================================

def show_image(image_path):
    """Display image in a resizable OpenCV window."""
    img = cv2.imread(image_path)
    if img is None:
        print(f"  ❌ Could not load: {image_path}")
        return None

    # Resize for display if too large
    h, w = img.shape[:2]
    max_dim = 900
    if max(h, w) > max_dim:
        scale = max_dim / max(h, w)
        display = cv2.resize(img, (int(w * scale), int(h * scale)))
    else:
        display = img

    window_name = f"Document — {Path(image_path).name} (press any key to continue)"
    cv2.imshow(window_name, display)
    cv2.waitKey(1)  # Show without blocking
    return window_name


def annotate_one_image(image_path, fields, existing_annotation=None):
    """
    Annotate a single image interactively.
    Returns annotation dict or None if skipped.
    """
    filename = Path(image_path).name
    print(f"\n{'─'*60}")
    print(f"  Image: {filename}")
    print(f"  Path:  {image_path}")
    print(f"{'─'*60}")

    # Show the image
    window = show_image(image_path)
    if window is None:
        return None

    # Ask document type
    print(f"\n  Document type:")
    for key, dtype in DOC_TYPE_OPTIONS.items():
        print(f"    {key}. {dtype}")
    
    doc_type_input = input(f"  Select [1-4, or Enter for 'id_card']: ").strip()
    doc_type = DOC_TYPE_OPTIONS.get(doc_type_input, 'id_card')

    # Annotate fields
    print(f"\n  Type the value you see for each field.")
    print(f"  Press Enter to skip a field, 'q' to quit annotation.\n")

    annotation_fields = {}
    for field_key, field_description in fields:
        # Show existing value if resuming
        default = ""
        if existing_annotation and field_key in existing_annotation.get("fields", {}):
            default = existing_annotation["fields"][field_key]
            prompt = f"  {field_description} [{default}]: "
        else:
            prompt = f"  {field_description}: "

        value = input(prompt).strip()

        if value.lower() == 'q':
            cv2.destroyAllWindows()
            return "QUIT"

        # Keep existing value if user just pressed Enter
        if not value and default:
            value = default

        if value:
            annotation_fields[field_key] = value

    # Optional notes
    notes = input(f"\n  Notes (quality issues, etc. — Enter to skip): ").strip()

    cv2.destroyAllWindows()

    annotation = {
        "image": filename,
        "image_path": str(image_path),
        "document_type": doc_type,
        "fields": annotation_fields,
        "annotator_notes": notes if notes else "",
        "annotated_at": datetime.now().isoformat(),
    }

    # Summary
    filled = len([v for v in annotation_fields.values() if v])
    print(f"\n  ✓ Annotated {filled}/{len(fields)} fields for {filename}")

    return annotation


def collect_images(input_path):
    """Collect all image paths from a file or directory."""
    input_path = Path(input_path)

    if input_path.is_file():
        return [str(input_path)]

    if input_path.is_dir():
        images = []
        for root, dirs, files in os.walk(input_path):
            for f in sorted(files):
                if Path(f).suffix.lower() in IMAGE_EXTENSIONS:
                    images.append(os.path.join(root, f))
        return images

    print(f"❌ Path not found: {input_path}")
    return []


def load_existing_annotations(output_dir):
    """Load already-completed annotations for resume mode."""
    existing = {}
    output_path = Path(output_dir)
    if not output_path.exists():
        return existing

    for json_file in output_path.glob("*.json"):
        if json_file.name == "summary.json":
            continue
        try:
            with open(json_file) as f:
                data = json.load(f)
            if "image" in data:
                existing[data["image"]] = data
        except:
            pass
    return existing


# ================================================================
# MAIN
# ================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Annotate identity documents for OCR evaluation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/annotate_documents.py --input data/midv500/01_alb_id/images/CA --output annotations/
  python scripts/annotate_documents.py --input my_documents/ --output annotations/ --quick
  python scripts/annotate_documents.py --input my_documents/ --output annotations/ --resume
        """,
    )
    parser.add_argument("--input", type=str, required=True,
                        help="Image file or folder to annotate")
    parser.add_argument("--output", type=str, default="./annotations",
                        help="Output folder for JSON annotations")
    parser.add_argument("--quick", action="store_true",
                        help="Quick mode: fewer fields (essential only)")
    parser.add_argument("--resume", action="store_true",
                        help="Skip already annotated images")
    parser.add_argument("--max", type=int, default=None,
                        help="Max number of images to annotate")

    args = parser.parse_args()

    # Setup
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    fields = FIELDS_QUICK if args.quick else FIELDS_FULL

    # Collect images
    images = collect_images(args.input)
    if not images:
        print("No images found.")
        sys.exit(1)

    # Load existing annotations for resume
    existing = load_existing_annotations(args.output) if args.resume else {}
    if existing:
        print(f"  Found {len(existing)} existing annotations (resume mode)")

    # Apply max limit
    if args.max:
        images = images[:args.max]

    print(f"\n{'='*60}")
    print(f"  E-Chifa Document Annotation Tool")
    print(f"{'='*60}")
    print(f"  Images to annotate: {len(images)}")
    print(f"  Fields per image:   {len(fields)}")
    print(f"  Output:             {output_dir}/")
    print(f"  Mode:               {'quick' if args.quick else 'full'}")
    print(f"\n  Controls:")
    print(f"    Enter → skip field")
    print(f"    q     → quit and save progress")
    print(f"    s     → skip this image entirely")

    # Annotate
    annotations = []
    skipped = 0

    for i, image_path in enumerate(images):
        filename = Path(image_path).name

        # Skip if already annotated (resume mode)
        if filename in existing:
            print(f"\n  ⏭ Skipping {filename} (already annotated)")
            annotations.append(existing[filename])
            continue

        print(f"\n  [{i+1}/{len(images)}]")

        # Check for skip
        result = annotate_one_image(image_path, fields, existing.get(filename))

        if result == "QUIT":
            print(f"\n  Quitting — saving {len(annotations)} annotations...")
            break
        elif result is None:
            skipped += 1
            continue
        else:
            annotations.append(result)

            # Save immediately (in case of crash)
            safe_name = filename.replace('.', '_').replace(' ', '_')
            json_path = output_dir / f"{safe_name}.json"
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(result, f, indent=2, ensure_ascii=False)

    # Save summary
    summary = {
        "total_annotated": len(annotations),
        "total_skipped": skipped,
        "fields_used": [f[0] for f in fields],
        "mode": "quick" if args.quick else "full",
        "date": datetime.now().isoformat(),
        "annotations": annotations,
    }
    summary_path = output_dir / "summary.json"
    with open(summary_path, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    # Final report
    print(f"\n{'='*60}")
    print(f"  ANNOTATION COMPLETE")
    print(f"{'='*60}")
    print(f"  Annotated: {len(annotations)} images")
    print(f"  Skipped:   {skipped} images")
    print(f"  Output:    {output_dir}/")
    print(f"  Summary:   {summary_path}")

    # Field completion stats
    if annotations:
        field_counts = {}
        for a in annotations:
            for key in a.get("fields", {}):
                field_counts[key] = field_counts.get(key, 0) + 1

        print(f"\n  Field completion:")
        for field_key, _ in fields:
            count = field_counts.get(field_key, 0)
            pct = count / len(annotations) * 100
            bar = '█' * int(pct / 5)
            print(f"    {field_key:20s}: {count:3d}/{len(annotations)} ({pct:.0f}%) {bar}")


if __name__ == "__main__":
    main()
