# scripts/debug_face_detection.py
import sys, cv2, numpy as np
sys.path.insert(0, '.')

import matplotlib.pyplot as plt
from facenet_pytorch import MTCNN
import torch

device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')

# Test 3 configurations de MTCNN
configs = {
    'Standard':  MTCNN(keep_all=True, device=device),
    'Sensitive': MTCNN(keep_all=True, device=device, min_face_size=15,
                       thresholds=[0.4, 0.5, 0.5], factor=0.6),
    'VeryLow':   MTCNN(keep_all=True, device=device, min_face_size=10,
                       thresholds=[0.3, 0.4, 0.4], factor=0.5),
}

img_path = r'.\data\synthetic_passports\files\1.png'
img = cv2.imread(img_path)
print(f"Image: {img.shape[1]}x{img.shape[0]}px")

# Affiche l'image
plt.figure(figsize=(8, 5))
plt.imshow(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
plt.title(f"Passport image — {img.shape[1]}x{img.shape[0]}")
plt.axis('off')
plt.savefig('debug_passport.png', dpi=100, bbox_inches='tight')
plt.show()
print("Image saved: debug_passport.png")

rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

for name, detector in configs.items():
    boxes, probs, _ = detector.detect(rgb, landmarks=True)
    if boxes is not None and len(boxes) > 0:
        print(f"\n{name}: {len(boxes)} face(s) detected")
        for j, (box, prob) in enumerate(zip(boxes, probs)):
            print(f"  Face {j+1}: conf={prob:.3f}, size={(box[2]-box[0]):.0f}x{box[3]-box[1]:.0f}px")
    else:
        print(f"\n{name}: NO FACE DETECTED")