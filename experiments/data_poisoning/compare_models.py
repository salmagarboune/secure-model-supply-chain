
# Étape 14 — Comparaison des modèles original et empoisonné

from pathlib import Path
import sys
import json
import csv

import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from torchvision import datasets, transforms

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = PROJECT_ROOT / "src"
DATA_DIR = PROJECT_ROOT / "data" / "raw"
OUTPUT_DIR = PROJECT_ROOT / "experiments" / "data_poisoning"

sys.path.insert(0, str(SRC_DIR))
from model import FashionCNN

BATCH_SIZE = 64
DEVICE = torch.device("cpu")

MODEL_PATHS = {
    "original": PROJECT_ROOT / "artifacts" / "fashion_cnn.pth",
    "poisoned": OUTPUT_DIR / "fashion_cnn_poisoned.pth"
}


def evaluate_model(model, loader, class_names):
    model.eval()

    criterion = nn.CrossEntropyLoss()
    total_loss = 0.0
    total_correct = 0
    total_samples = 0

    num_classes = len(class_names)
    confusion = torch.zeros(
        num_classes, num_classes, dtype=torch.int64
    )

    with torch.no_grad():
        for images, labels in loader:
            images = images.to(DEVICE)
            labels = labels.to(DEVICE)

            outputs = model(images)
            loss = criterion(outputs, labels)
            predictions = outputs.argmax(dim=1)

            total_loss += loss.item()
            total_correct += (predictions == labels).sum().item()
            total_samples += labels.size(0)

            indices = labels * num_classes + predictions
            confusion += torch.bincount(
                indices,
                minlength=num_classes * num_classes
            ).reshape(num_classes, num_classes)

    class_results = {}

    for i, class_name in enumerate(class_names):
        class_total = confusion[i].sum().item()
        class_correct = confusion[i, i].item()

        class_results[class_name] = {
            "correct": class_correct,
            "total": class_total,
            "accuracy": 100 * class_correct / class_total
        }

    return {
        "loss": total_loss / len(loader),
        "accuracy": 100 * total_correct / total_samples,
        "total_samples": total_samples,
        "class_results": class_results,
        "confusion_matrix": confusion.tolist()
    }


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print("Chargement du jeu de test original...")

    test_dataset = datasets.FashionMNIST(
        root=str(DATA_DIR),
        train=False,
        download=False,
        transform=transforms.ToTensor()
    )

    test_loader = DataLoader(
        test_dataset,
        batch_size=BATCH_SIZE,
        shuffle=False
    )

    class_names = test_dataset.classes
    results = {}

    for model_name, model_path in MODEL_PATHS.items():
        print(f"\nÉvaluation du modèle : {model_name}")

        if not model_path.exists():
            raise FileNotFoundError(
                f"Modèle introuvable : {model_path}"
            )

        model = FashionCNN().to(DEVICE)
        state = torch.load(
            model_path,
            map_location=DEVICE,
            weights_only=True
        )
        model.load_state_dict(state)

        results[model_name] = evaluate_model(
            model, test_loader, class_names
        )

        print(
            f"Accuracy : {results[model_name]['accuracy']:.2f}%"
        )
        print(
            f"Loss : {results[model_name]['loss']:.4f}"
        )

    original_accuracy = results["original"]["accuracy"]
    poisoned_accuracy = results["poisoned"]["accuracy"]

    degradation = original_accuracy - poisoned_accuracy

    print("\n========== COMPARAISON GLOBALE ==========")
    print(f"Modèle original : {original_accuracy:.2f}%")
    print(f"Modèle empoisonné : {poisoned_accuracy:.2f}%")
    print(f"Différence : {degradation:.2f} points")

    print("\n========== ACCURACY PAR CLASSE ==========")

    for class_name in class_names:
        original = results["original"]["class_results"][class_name]["accuracy"]
        poisoned = results["poisoned"]["class_results"][class_name]["accuracy"]

        print(
            f"{class_name:20s} | "
            f"Original: {original:6.2f}% | "
            f"Empoisonné: {poisoned:6.2f}% | "
            f"Différence: {original - poisoned:+6.2f}"
        )

    comparison = {
        "test_samples": len(test_dataset),
        "original_accuracy": original_accuracy,
        "poisoned_accuracy": poisoned_accuracy,
        "degradation_percentage_points": degradation,
        "models": results
    }

    json_path = OUTPUT_DIR / "model_comparison.json"

    with open(json_path, "w", encoding="utf-8") as file:
        json.dump(comparison, file, indent=4)

    for model_name in MODEL_PATHS:
        csv_path = OUTPUT_DIR / f"confusion_matrix_{model_name}.csv"

        with open(csv_path, "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(["Actual / Predicted"] + class_names)

            for class_name, row in zip(
                class_names,
                results[model_name]["confusion_matrix"]
            ):
                writer.writerow([class_name] + row)

    print("\nFichiers de comparaison sauvegardés :")
    print(json_path)
    print(OUTPUT_DIR / "confusion_matrix_original.csv")
    print(OUTPUT_DIR / "confusion_matrix_poisoned.csv")


if __name__ == "__main__":
    main()
