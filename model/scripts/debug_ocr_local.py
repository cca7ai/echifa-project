# scripts/debug_ocr_local.py
import sys, cv2
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, '.')

from app.core.ocr_engine import OCREngine
from app.core.preprocessing import ImagePreprocessor

preprocessor = ImagePreprocessor()
ocr = OCREngine()

img = cv2.imread(r'.\data\synthetic_passports\files\1.png')
result = preprocessor.process_document(img)

print(f"Image size: {img.shape}")
print(f"Preprocessed: {result.image.shape}")

text = ocr.extract_text(result.image)
print(f"\nOCR text ({len(text)} chars):")
print(text[:500])

dets = ocr.extract_text_detailed(result.image)
print(f"\nDetections: {len(dets)}")
for d in dets[:20]:
    print(f"  [{d['language']}] conf={d['confidence']:.2f}: {d['text']}")
