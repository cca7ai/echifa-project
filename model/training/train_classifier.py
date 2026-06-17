"""
Document Classification Training Script.

Trains 3 models (EfficientNet-B0, ResNet-50, MobileNetV3-Large),
logs everything to MLflow, and exports the best model.

Usage:
    cd echifa/model

    # Full training (3 models)
    python training/train_classifier.py --data data/midv500 --epochs 20

    # Train a single model
    python training/train_classifier.py --data data/midv500 --model efficientnet_b0

    # Quick test run (2 epochs, small batch)
    python training/train_classifier.py --data data/midv500 --epochs 2 --batch-size 8 --quick

    # View MLflow results
    mlflow ui                  # opens http://localhost:5000

Produces:
    weights/best_classifier.pth         — best model weights
    weights/classifier_config.json      — model name + class mapping
    mlruns/                             — MLflow experiment logs
"""

import sys
import json
import time
import argparse
from pathlib import Path
from collections import Counter

import numpy as np
import torch
import torch.nn as nn
from torch.optim import AdamW
from torch.optim.lr_scheduler import CosineAnnealingLR
import timm
from sklearn.metrics import (
    classification_report,
    confusion_matrix,
    f1_score,
    accuracy_score,
)

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from training.dataset import (
    create_dataloaders,
    CLASS_NAMES,
    NUM_CLASSES,
)

# MLflow — imported with fallback if not installed
try:
    import mlflow
    import mlflow.pytorch
    MLFLOW_AVAILABLE = True
except ImportError:
    MLFLOW_AVAILABLE = False
    print("⚠ MLflow not installed. Run: pip install mlflow")
    print("  Training will proceed but results won't be tracked.\n")


# ================================================================
# MODEL DEFINITIONS
# ================================================================

# Models to compare — all use timm (PyTorch Image Models)
MODEL_CONFIGS = {
    "efficientnet_b0": {
        "timm_name": "efficientnet_b0",
        "input_size": 224,
        "description": "Best accuracy/size ratio for simple classification",
    },
    "resnet50": {
        "timm_name": "resnet50",
        "input_size": 224,
        "description": "Classic baseline, very stable and well-documented",
    },
    "mobilenetv3_large": {
        "timm_name": "mobilenetv3_large_100",
        "input_size": 224,
        "description": "Designed for mobile/edge, fast inference",
    },
}


def create_model(model_name: str, num_classes: int, pretrained: bool = True) -> nn.Module:
    """
    Create a classification model using timm.

    timm.create_model handles:
    - Loading pretrained ImageNet weights
    - Replacing the final classification head with num_classes outputs

    Args:
        model_name: Key from MODEL_CONFIGS.
        num_classes: Number of output classes (4 for us).
        pretrained: Use ImageNet pretrained weights.

    Returns:
        PyTorch model ready for fine-tuning.
    """
    config = MODEL_CONFIGS[model_name]
    model = timm.create_model(
        config["timm_name"],
        pretrained=pretrained,
        num_classes=num_classes,
    )

    # Count parameters
    total_params = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"  {model_name}: {total_params/1e6:.1f}M params ({trainable_params/1e6:.1f}M trainable)")

    return model


# ================================================================
# TRAINING LOOP
# ================================================================

def train_one_epoch(
    model: nn.Module,
    train_loader,
    criterion: nn.Module,
    optimizer,
    device: torch.device,
) -> tuple[float, float]:
    """Train for one epoch. Returns (avg_loss, accuracy)."""
    model.train()
    running_loss = 0.0
    correct = 0
    total = 0

    for images, labels in train_loader:
        images, labels = images.to(device), labels.to(device)

        optimizer.zero_grad()
        outputs = model(images)
        loss = criterion(outputs, labels)
        loss.backward()
        optimizer.step()

        running_loss += loss.item() * images.size(0)
        _, predicted = outputs.max(1)
        total += labels.size(0)
        correct += predicted.eq(labels).sum().item()

    avg_loss = running_loss / total
    accuracy = correct / total
    return avg_loss, accuracy


@torch.no_grad()
def evaluate(
    model: nn.Module,
    data_loader,
    criterion: nn.Module,
    device: torch.device,
) -> tuple[float, float, list[int], list[int]]:
    """Evaluate on val/test set. Returns (avg_loss, accuracy, all_preds, all_labels)."""
    model.eval()
    running_loss = 0.0
    correct = 0
    total = 0
    all_preds = []
    all_labels = []

    for images, labels in data_loader:
        images, labels = images.to(device), labels.to(device)

        outputs = model(images)
        loss = criterion(outputs, labels)

        running_loss += loss.item() * images.size(0)
        _, predicted = outputs.max(1)
        total += labels.size(0)
        correct += predicted.eq(labels).sum().item()

        all_preds.extend(predicted.cpu().numpy())
        all_labels.extend(labels.cpu().numpy())

    avg_loss = running_loss / total
    accuracy = correct / total
    return avg_loss, accuracy, all_preds, all_labels


def measure_inference_time(model: nn.Module, device: torch.device, input_size: int = 224, n_runs: int = 50) -> float:
    """Measure average inference time per image in milliseconds."""
    model.eval()
    dummy = torch.randn(1, 3, input_size, input_size).to(device)

    # Warmup
    for _ in range(10):
        model(dummy)

    if device.type == "cuda":
        torch.cuda.synchronize()

    start = time.time()
    for _ in range(n_runs):
        model(dummy)
    if device.type == "cuda":
        torch.cuda.synchronize()
    elapsed = (time.time() - start) / n_runs * 1000  # ms

    return elapsed


# ================================================================
# SINGLE MODEL TRAINING
# ================================================================

def train_model(
    model_name: str,
    train_loader,
    val_loader,
    test_loader,
    device: torch.device,
    epochs: int = 20,
    lr: float = 1e-3,
    weight_decay: float = 1e-4,
    output_dir: str = "./weights",
) -> dict:
    """
    Train a single model with two-phase fine-tuning:
    Phase 1: Train only the classification head (last layer)
    Phase 2: Unfreeze last layers and train with lower LR

    Returns a dict of final metrics.
    """
    print(f"\n{'='*60}")
    print(f"  Training: {model_name}")
    print(f"{'='*60}")

    config = MODEL_CONFIGS[model_name]
    model = create_model(model_name, NUM_CLASSES, pretrained=True)
    model = model.to(device)

    criterion = nn.CrossEntropyLoss()
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # --- Phase 1: Freeze backbone, train head only ---
    # This adapts the output layer to our 4 classes quickly
    print(f"\n  Phase 1: Training classification head only...")

    # Freeze all parameters
    for param in model.parameters():
        param.requires_grad = False
    # Unfreeze the classifier head (timm stores it differently per model)
    classifier = model.get_classifier()
    for param in classifier.parameters():
        param.requires_grad = True

    phase1_epochs = max(1, epochs // 4)  # 25% of total epochs
    optimizer = AdamW(filter(lambda p: p.requires_grad, model.parameters()), lr=lr)

    for epoch in range(phase1_epochs):
        train_loss, train_acc = train_one_epoch(model, train_loader, criterion, optimizer, device)
        val_loss, val_acc, _, _ = evaluate(model, val_loader, criterion, device)
        print(f"    Epoch {epoch+1}/{phase1_epochs} — "
              f"train_loss: {train_loss:.4f}, train_acc: {train_acc:.3f}, "
              f"val_loss: {val_loss:.4f}, val_acc: {val_acc:.3f}")

        if MLFLOW_AVAILABLE:
            mlflow.log_metrics({
                "train_loss": train_loss,
                "train_acc": train_acc,
                "val_loss": val_loss,
                "val_acc": val_acc,
            }, step=epoch)

    # --- Phase 2: Unfreeze backbone, fine-tune everything ---
    print(f"\n  Phase 2: Fine-tuning full model...")

    for param in model.parameters():
        param.requires_grad = True

    phase2_epochs = epochs - phase1_epochs
    # Lower LR for backbone to avoid destroying pretrained features
    optimizer = AdamW(model.parameters(), lr=lr * 0.1, weight_decay=weight_decay)
    scheduler = CosineAnnealingLR(optimizer, T_max=phase2_epochs)

    best_val_acc = 0.0
    best_weights_path = output_path / f"{model_name}_best.pth"

    for epoch in range(phase2_epochs):
        train_loss, train_acc = train_one_epoch(model, train_loader, criterion, optimizer, device)
        val_loss, val_acc, _, _ = evaluate(model, val_loader, criterion, device)
        scheduler.step()

        current_lr = optimizer.param_groups[0]["lr"]
        global_epoch = phase1_epochs + epoch + 1
        print(f"    Epoch {global_epoch}/{epochs} — "
              f"train_loss: {train_loss:.4f}, train_acc: {train_acc:.3f}, "
              f"val_loss: {val_loss:.4f}, val_acc: {val_acc:.3f}, lr: {current_lr:.6f}")

        if MLFLOW_AVAILABLE:
            mlflow.log_metrics({
                "train_loss": train_loss,
                "train_acc": train_acc,
                "val_loss": val_loss,
                "val_acc": val_acc,
                "lr": current_lr,
            }, step=global_epoch)

        # Save best model
        if val_acc > best_val_acc:
            best_val_acc = val_acc
            torch.save(model.state_dict(), best_weights_path)
            print(f"    ✓ New best model saved (val_acc: {val_acc:.4f})")

    # --- Final evaluation on test set ---
    print(f"\n  Evaluating on test set...")
    model.load_state_dict(torch.load(best_weights_path, weights_only=True))
    test_loss, test_acc, test_preds, test_labels = evaluate(model, test_loader, criterion, device)
    test_f1 = f1_score(test_labels, test_preds, average="weighted")

    # Inference time
    inference_ms = measure_inference_time(model, device, config["input_size"])

    # Classification report
    report = classification_report(test_labels, test_preds, target_names=CLASS_NAMES, digits=3)
    cm = confusion_matrix(test_labels, test_preds)

    print(f"\n  Test Results:")
    print(f"    Accuracy:  {test_acc:.4f}")
    print(f"    F1-score:  {test_f1:.4f}")
    print(f"    Inference: {inference_ms:.1f}ms/image")
    print(f"\n{report}")
    print(f"  Confusion Matrix:\n{cm}")

    # Model size
    model_size_mb = best_weights_path.stat().st_size / (1024 * 1024)

    # Log to MLflow
    if MLFLOW_AVAILABLE:
        mlflow.log_metrics({
            "test_acc": test_acc,
            "test_f1": test_f1,
            "test_loss": test_loss,
            "inference_ms": inference_ms,
            "model_size_mb": model_size_mb,
        })
        mlflow.log_text(report, f"{model_name}_classification_report.txt")
        mlflow.log_text(str(cm.tolist()), f"{model_name}_confusion_matrix.txt")

    results = {
        "model_name": model_name,
        "test_acc": test_acc,
        "test_f1": test_f1,
        "test_loss": test_loss,
        "inference_ms": inference_ms,
        "model_size_mb": model_size_mb,
        "best_val_acc": best_val_acc,
        "weights_path": str(best_weights_path),
    }

    return results


# ================================================================
# MAIN: COMPARE ALL MODELS
# ================================================================

def compare_models(
    dataset_root: str,
    models_to_train: list[str],
    epochs: int = 20,
    batch_size: int = 32,
    lr: float = 1e-3,
    output_dir: str = "./weights",
    num_workers: int = 4,
):
    """Train and compare multiple models."""

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"\n  Device: {device}")
    if device.type == "cuda":
        print(f"  GPU: {torch.cuda.get_device_name(0)}")

    # Create dataloaders (shared across all models for fair comparison)
    train_loader, val_loader, test_loader, all_samples = create_dataloaders(
        dataset_root=dataset_root,
        batch_size=batch_size,
        input_size=224,  # All 3 models use 224
        num_workers=num_workers,
    )

    all_results = []

    for model_name in models_to_train:
        # Each model gets its own MLflow run
        if MLFLOW_AVAILABLE:
            with mlflow.start_run(run_name=model_name):
                mlflow.log_params({
                    "model": model_name,
                    "epochs": epochs,
                    "batch_size": batch_size,
                    "lr": lr,
                    "num_classes": NUM_CLASSES,
                    "class_names": str(CLASS_NAMES),
                    "dataset_size": len(all_samples),
                    "device": str(device),
                })

                results = train_model(
                    model_name=model_name,
                    train_loader=train_loader,
                    val_loader=val_loader,
                    test_loader=test_loader,
                    device=device,
                    epochs=epochs,
                    lr=lr,
                    output_dir=output_dir,
                )
                all_results.append(results)
        else:
            results = train_model(
                model_name=model_name,
                train_loader=train_loader,
                val_loader=val_loader,
                test_loader=test_loader,
                device=device,
                epochs=epochs,
                lr=lr,
                output_dir=output_dir,
            )
            all_results.append(results)

    # --- COMPARISON SUMMARY ---
    print(f"\n{'='*70}")
    print(f"  MODEL COMPARISON SUMMARY")
    print(f"{'='*70}")
    print(f"\n  {'Model':<22s} {'Accuracy':>9s} {'F1':>7s} {'Inference':>10s} {'Size':>8s}")
    print(f"  {'-'*22} {'-'*9} {'-'*7} {'-'*10} {'-'*8}")

    best_result = None
    for r in all_results:
        marker = ""
        if best_result is None or r["test_f1"] > best_result["test_f1"]:
            best_result = r
        print(f"  {r['model_name']:<22s} {r['test_acc']:>8.4f} {r['test_f1']:>7.4f} "
              f"{r['inference_ms']:>8.1f}ms {r['model_size_mb']:>6.1f}MB")

    print(f"\n  ★ Best model: {best_result['model_name']} "
          f"(F1: {best_result['test_f1']:.4f}, Acc: {best_result['test_acc']:.4f})")

    # --- EXPORT BEST MODEL ---
    # Copy best weights to the standard path used by the inference code
    import shutil
    final_weights = Path(output_dir) / "best_classifier.pth"
    shutil.copy2(best_result["weights_path"], final_weights)

    # Save config so the inference code knows which model architecture to load
    config = {
        "model_name": best_result["model_name"],
        "timm_name": MODEL_CONFIGS[best_result["model_name"]]["timm_name"],
        "num_classes": NUM_CLASSES,
        "class_names": CLASS_NAMES,
        "input_size": MODEL_CONFIGS[best_result["model_name"]]["input_size"],
        "test_accuracy": best_result["test_acc"],
        "test_f1": best_result["test_f1"],
    }
    config_path = Path(output_dir) / "classifier_config.json"
    with open(config_path, "w") as f:
        json.dump(config, f, indent=2)

    print(f"\n  Exported:")
    print(f"    Weights: {final_weights}")
    print(f"    Config:  {config_path}")

    if MLFLOW_AVAILABLE:
        print(f"\n  Run 'mlflow ui' to view detailed experiment results.")

    return best_result


# ================================================================
# CLI ENTRY POINT
# ================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Train document classification models with MLflow tracking",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Train all 3 models, 20 epochs
  python training/train_classifier.py --data data/midv500 --epochs 20

  # Train only EfficientNet
  python training/train_classifier.py --data data/midv500 --model efficientnet_b0

  # Quick test (2 epochs)
  python training/train_classifier.py --data data/midv500 --epochs 2 --quick
        """,
    )
    parser.add_argument("--data", type=str, required=True, help="Path to midv500/ dataset folder")
    parser.add_argument("--epochs", type=int, default=20, help="Number of training epochs (default: 20)")
    parser.add_argument("--batch-size", type=int, default=32, help="Batch size (default: 32)")
    parser.add_argument("--lr", type=float, default=1e-3, help="Learning rate (default: 0.001)")
    parser.add_argument("--model", type=str, default=None,
                        choices=list(MODEL_CONFIGS.keys()),
                        help="Train a single model (default: train all 3)")
    parser.add_argument("--output", type=str, default="./weights", help="Output dir for weights")
    parser.add_argument("--workers", type=int, default=4, help="DataLoader workers (default: 4)")
    parser.add_argument("--quick", action="store_true", help="Quick mode: reduce workers for small datasets")
    parser.add_argument("--experiment", type=str, default="echifa-doc-classifier",
                        help="MLflow experiment name")

    args = parser.parse_args()

    # Setup MLflow
    if MLFLOW_AVAILABLE:
        mlflow.set_experiment(args.experiment)
        print(f"  MLflow experiment: {args.experiment}")

    # Select models to train
    if args.model:
        models = [args.model]
    else:
        models = list(MODEL_CONFIGS.keys())

    # Quick mode adjustments
    num_workers = 0 if args.quick else args.workers

    print(f"\n  Models to train: {models}")
    print(f"  Epochs: {args.epochs}")
    print(f"  Batch size: {args.batch_size}")
    print(f"  Dataset: {args.data}")

    best = compare_models(
        dataset_root=args.data,
        models_to_train=models,
        epochs=args.epochs,
        batch_size=args.batch_size,
        lr=args.lr,
        output_dir=args.output,
        num_workers=num_workers,
    )

    print(f"\n{'='*60}")
    print(f"  TRAINING COMPLETE")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
