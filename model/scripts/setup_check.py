"""
Quick setup verification for E-Chifa ML pipeline.

Run this FIRST to verify all dependencies are installed:
    cd echifa/model
    python scripts/setup_check.py

If anything fails, it tells you exactly what to install.
"""

import sys


def check(name: str, import_name: str = None, min_version: str = None):
    """Check if a package is installed and importable."""
    import_name = import_name or name
    try:
        mod = __import__(import_name)
        version = getattr(mod, "__version__", "unknown")
        print(f"  ✓ {name:25s} {version}")
        return True
    except ImportError:
        print(f"  ✗ {name:25s} NOT INSTALLED")
        return False


def main():
    print("=" * 60)
    print("  E-Chifa ML Service — Dependency Check")
    print("=" * 60)

    all_ok = True

    print("\n--- Core ---")
    all_ok &= check("Python", "sys")
    print(f"  → Python {sys.version.split()[0]}")
    all_ok &= check("fastapi")
    all_ok &= check("uvicorn")
    all_ok &= check("pydantic")

    print("\n--- Image Processing ---")
    all_ok &= check("opencv (cv2)", "cv2")
    all_ok &= check("Pillow (PIL)", "PIL")
    all_ok &= check("numpy")

    print("\n--- ML / Deep Learning ---")
    all_ok &= check("torch")
    all_ok &= check("torchvision")

    # Check CUDA availability
    try:
        import torch
        if torch.cuda.is_available():
            print(f"  → CUDA available: {torch.cuda.get_device_name(0)}")
        else:
            print(f"  → CUDA: not available (will use CPU — slower but works)")
    except ImportError:
        pass

    print("\n--- Face Detection & Matching ---")
    all_ok &= check("facenet-pytorch", "facenet_pytorch")

    print("\n--- OCR ---")
    all_ok &= check("pytesseract")
    # Check if tesseract binary is available
    try:
        import pytesseract
        pytesseract.get_tesseract_version()
        print(f"  → Tesseract binary: found")
    except Exception:
        print(f"  ⚠ Tesseract binary not found. Install:")
        print(f"    Ubuntu: sudo apt install tesseract-ocr tesseract-ocr-fra tesseract-ocr-ara")
        print(f"    macOS:  brew install tesseract")

    print("\n--- NER ---")
    all_ok &= check("spacy")

    print("\n--- Utilities ---")
    all_ok &= check("loguru")
    all_ok &= check("timm")

    print("\n" + "=" * 60)
    if all_ok:
        print("  ✓ ALL DEPENDENCIES OK — Ready to go!")
    else:
        print("  ⚠ Some dependencies are missing.")
        print("  Run: pip install -r requirements.txt")
    print("=" * 60)


if __name__ == "__main__":
    main()
