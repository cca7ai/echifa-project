"""
MIDV-500 Dataset Loader for Document Classification.

Handles:
- Scanning the MIDV-500 directory structure
- Mapping folder names to 4 classes (carte_identite, passeport, permis_conduire, autre)
- Train/Val/Test split (stratified by class)
- Data augmentation for training set
- PyTorch Dataset + DataLoader creation

Dataset structure expected:
    midv500/
    ├── 01_alb_id/
    │   ├── images/
    │   │   ├── 01_alb_id.tif          ← template (included)
    │   │   ├── CA/                     ← clip folder
    │   │   │   ├── CA01_01.jpg         ← frame (included)
    │   │   │   ├── CA02_01.jpg
    │   │   │   └── ...
    │   │   └── TA/
    │   └── ground_truth/               ← ignored for classification
    ├── 18_dza_passport/
    └── ...

Class mapping rules:
    Folder name contains "_id" or "_id_new"   → carte_identite
    Folder name contains "_passport"           → passeport
    Folder name contains "_drvlic"             → permis_conduire
    Everything else (_bordercrossing, _ssn82)  → autre
"""

import os
from pathlib import Path
from collections import Counter

import numpy as np
import torch
from torch.utils.data import Dataset, DataLoader, WeightedRandomSampler
from torchvision import transforms
from PIL import Image
from sklearn.model_selection import train_test_split


# ================================================================
# CLASS MAPPING
# ================================================================

# 4 classes: indices must be consecutive starting from 0
CLASS_NAMES = ["carte_identite", "passeport", "permis_conduire", "autre"]
CLASS_TO_IDX = {name: idx for idx, name in enumerate(CLASS_NAMES)}
NUM_CLASSES = len(CLASS_NAMES)

# Supported image extensions
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}


def folder_name_to_class(folder_name: str) -> str:
    """
    Map a MIDV-500 folder name to one of our 4 classes.

    Examples:
        "01_alb_id"         → "carte_identite"
        "20_esp_id_new"     → "carte_identite"
        "18_dza_passport"   → "passeport"
        "19_esp_drvlic"     → "permis_conduire"
        "42_usa_ssn82"      → "autre"
        "03_aze_border..."  → "autre"
    """
    name = folder_name.lower()

    # Order matters: check _id_new before _id to avoid false match
    if "_id_new" in name or "_id" in name:
        return "carte_identite"
    elif "_passport" in name:
        return "passeport"
    elif "_drvlic" in name:
        return "permis_conduire"
    else:
        return "autre"


# ================================================================
# DATASET SCANNING
# ================================================================

def scan_midv500(dataset_root: str) -> list[dict]:
    """
    Scan the MIDV-500 directory and collect all image paths with labels.

    Returns a list of dicts:
        [{"path": "/path/to/image.jpg", "class": "passeport", "label": 1, "source": "18_dza_passport"}, ...]
    """
    dataset_root = Path(dataset_root)
    samples = []

    if not dataset_root.exists():
        raise FileNotFoundError(f"Dataset root not found: {dataset_root}")

    # Each subdirectory is a document type (e.g., "01_alb_id")
    for doc_folder in sorted(dataset_root.iterdir()):
        if not doc_folder.is_dir():
            continue

        class_name = folder_name_to_class(doc_folder.name)
        label = CLASS_TO_IDX[class_name]

        images_dir = doc_folder / "images"
        if not images_dir.exists():
            continue

        # Walk through all files in images/ (templates + clip folders)
        for root, dirs, files in os.walk(images_dir):
            for file in files:
                if Path(file).suffix.lower() in IMAGE_EXTENSIONS:
                    samples.append({
                        "path": str(Path(root) / file),
                        "class": class_name,
                        "label": label,
                        "source": doc_folder.name,
                    })

    return samples


def print_dataset_summary(samples: list[dict]) -> None:
    """Print a summary of the scanned dataset."""
    class_counts = Counter(s["class"] for s in samples)
    source_counts = Counter(s["source"] for s in samples)

    print(f"\n{'='*60}")
    print(f"  Dataset Summary: {len(samples)} total images")
    print(f"{'='*60}")
    print(f"\n  Class distribution:")
    for cls in CLASS_NAMES:
        count = class_counts.get(cls, 0)
        bar = "█" * (count // 10)
        print(f"    {cls:20s}: {count:5d}  {bar}")
    print(f"\n  Document types: {len(source_counts)}")
    print(f"  Image formats: {Counter(Path(s['path']).suffix.lower() for s in samples)}")


# ================================================================
# TRAIN / VAL / TEST SPLIT
# ================================================================

def split_dataset(
    samples: list[dict],
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    random_seed: int = 42,
) -> tuple[list[dict], list[dict], list[dict]]:
    """
    Stratified split into train/val/test sets.

    Stratification ensures each split has the same class proportions.
    We split by SOURCE (document type) not by individual image,
    to avoid data leakage (frames from the same document in both train and test).

    Args:
        samples: Full dataset from scan_midv500().
        val_ratio: Fraction for validation.
        test_ratio: Fraction for test.
        random_seed: For reproducibility.

    Returns:
        (train_samples, val_samples, test_samples)
    """
    # Group samples by source document
    sources = {}
    for s in samples:
        sources.setdefault(s["source"], []).append(s)

    # Get unique sources with their class
    source_list = list(sources.keys())
    source_labels = [sources[src][0]["label"] for src in source_list]

    # First split: train+val vs test
    train_val_sources, test_sources = train_test_split(
        source_list,
        test_size=test_ratio,
        stratify=source_labels,
        random_state=random_seed,
    )

    # Second split: train vs val
    train_val_labels = [sources[src][0]["label"] for src in train_val_sources]
    adjusted_val_ratio = val_ratio / (1 - test_ratio)

    train_sources, val_sources = train_test_split(
        train_val_sources,
        test_size=adjusted_val_ratio,
        stratify=train_val_labels,
        random_state=random_seed,
    )

    # Flatten back to samples
    train_samples = [s for src in train_sources for s in sources[src]]
    val_samples = [s for src in val_sources for s in sources[src]]
    test_samples = [s for src in test_sources for s in sources[src]]

    print(f"\n  Split (by source to prevent data leakage):")
    print(f"    Train: {len(train_samples):5d} images ({len(train_sources)} sources)")
    print(f"    Val:   {len(val_samples):5d} images ({len(val_sources)} sources)")
    print(f"    Test:  {len(test_samples):5d} images ({len(test_sources)} sources)")

    # Verify no leakage
    assert set(train_sources).isdisjoint(set(test_sources)), "Data leakage detected!"
    assert set(train_sources).isdisjoint(set(val_sources)), "Data leakage detected!"

    return train_samples, val_samples, test_samples


# ================================================================
# DATA AUGMENTATION
# ================================================================

def get_train_transforms(input_size: int = 224) -> transforms.Compose:
    """
    Training augmentations that simulate real-world conditions.

    These mimic what happens when an insured person photographs
    their document with a phone:
    - Slight rotation (document not perfectly aligned)
    - Perspective change (phone not parallel to document)
    - Brightness/contrast variation (different lighting)
    - Blur (slight camera shake)
    - JPEG artifacts (compression)
    """
    return transforms.Compose([
        transforms.Resize((input_size + 32, input_size + 32)),
        transforms.RandomCrop(input_size),
        transforms.RandomRotation(degrees=10),
        transforms.RandomPerspective(distortion_scale=0.15, p=0.3),
        transforms.ColorJitter(brightness=0.3, contrast=0.3, saturation=0.2, hue=0.05),
        transforms.RandomAdjustSharpness(sharpness_factor=0.5, p=0.2),
        transforms.GaussianBlur(kernel_size=3, sigma=(0.1, 1.0)),
        transforms.RandomHorizontalFlip(p=0.0),  # Never flip documents!
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])


def get_val_transforms(input_size: int = 224) -> transforms.Compose:
    """Validation/test transforms — no augmentation, just resize + normalize."""
    return transforms.Compose([
        transforms.Resize((input_size, input_size)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])


# ================================================================
# PYTORCH DATASET
# ================================================================

class DocumentDataset(Dataset):
    """
    PyTorch Dataset for document classification.

    Loads images lazily (only when __getitem__ is called),
    applies transforms, and returns (image_tensor, label).
    """

    def __init__(self, samples: list[dict], transform: transforms.Compose = None):
        self.samples = samples
        self.transform = transform

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, int]:
        sample = self.samples[idx]

        # Load image as RGB (PIL)
        image = Image.open(sample["path"]).convert("RGB")

        if self.transform:
            image = self.transform(image)

        return image, sample["label"]


# ================================================================
# DATALOADER FACTORY
# ================================================================

def create_dataloaders(
    dataset_root: str,
    batch_size: int = 32,
    input_size: int = 224,
    num_workers: int = 4,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
) -> tuple[DataLoader, DataLoader, DataLoader, list[dict]]:
    """
    Create train/val/test DataLoaders from the MIDV-500 dataset.

    Handles the full pipeline:
    1. Scan dataset
    2. Split (stratified, by source)
    3. Apply augmentation (train only)
    4. Create weighted sampler (handles class imbalance)
    5. Return DataLoaders

    Args:
        dataset_root: Path to midv500/ folder.
        batch_size: Batch size for training.
        input_size: Image size for the model (224 for most models).
        num_workers: Number of parallel data loading workers.

    Returns:
        (train_loader, val_loader, test_loader, all_samples)
    """
    # 1. Scan
    print(f"  Scanning dataset: {dataset_root}")
    all_samples = scan_midv500(dataset_root)
    print_dataset_summary(all_samples)

    # 2. Split
    train_samples, val_samples, test_samples = split_dataset(
        all_samples, val_ratio=val_ratio, test_ratio=test_ratio
    )

    # 3. Create datasets with appropriate transforms
    train_dataset = DocumentDataset(train_samples, get_train_transforms(input_size))
    val_dataset = DocumentDataset(val_samples, get_val_transforms(input_size))
    test_dataset = DocumentDataset(test_samples, get_val_transforms(input_size))

    # 4. Weighted sampler to handle class imbalance
    # Without this, the model would be biased toward carte_identite (19 sources)
    # vs permis_conduire (12 sources)
    train_labels = [s["label"] for s in train_samples]
    class_counts = Counter(train_labels)
    class_weights = {cls: 1.0 / count for cls, count in class_counts.items()}
    sample_weights = [class_weights[label] for label in train_labels]
    sampler = WeightedRandomSampler(sample_weights, num_samples=len(sample_weights))

    # 5. Create DataLoaders
    train_loader = DataLoader(
        train_dataset,
        batch_size=batch_size,
        sampler=sampler,      # Weighted sampling instead of shuffle
        num_workers=num_workers,
        pin_memory=True,
    )
    val_loader = DataLoader(
        val_dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=True,
    )
    test_loader = DataLoader(
        test_dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=True,
    )

    print(f"\n  DataLoaders created:")
    print(f"    Train: {len(train_loader)} batches × {batch_size}")
    print(f"    Val:   {len(val_loader)} batches × {batch_size}")
    print(f"    Test:  {len(test_loader)} batches × {batch_size}")

    return train_loader, val_loader, test_loader, all_samples
