
from pathlib import Path
import hashlib
import json

import torch
import torch.nn as nn

from safetensors.torch import load_file

from model import FashionCNN
from data_loader import get_data_loaders


PROJECT_ROOT = Path(__file__).resolve().parents[1]

MODEL_PATH = (
    PROJECT_ROOT
    / "artifacts"
    / "fashion_cnn.safetensors"
)

REPORT_DIR = PROJECT_ROOT / "reports"


def main():

    device = torch.device("cpu")

    _, _, test_loader = get_data_loaders()

    model = FashionCNN().to(device)

    state_dict = load_file(
        str(MODEL_PATH),
        device="cpu"
    )

    model.load_state_dict(state_dict, strict=True)
    model.eval()

    criterion = nn.CrossEntropyLoss()

    total_loss = 0.0
    correct = 0
    total = 0

    with torch.inference_mode():

        for images, labels in test_loader:

            images = images.to(device)
            labels = labels.to(device)

            outputs = model(images)

            loss = criterion(outputs, labels)

            total_loss += loss.item() * labels.size(0)

            predictions = outputs.argmax(dim=1)

            total += labels.size(0)

            correct += (
                predictions == labels
            ).sum().item()

    test_loss = total_loss / total
    test_accuracy = 100 * correct / total

    model_hash = hashlib.sha256(
        MODEL_PATH.read_bytes()
    ).hexdigest()

    results = {
        "model": MODEL_PATH.name,
        "serialization_format": "safetensors",
        "model_sha256": model_hash,
        "test_loss": test_loss,
        "test_accuracy": test_accuracy,
        "test_samples": total
    }

    output_dir = REPORT_DIR / "serialization"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = (
        output_dir / "safetensors_evaluation.json"
    )

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=4)

    print("===== SAFETENSORS FINAL EVALUATION =====")
    print("Test samples:", total)
    print(f"Test Loss: {test_loss:.4f}")
    print(f"Test Accuracy: {test_accuracy:.2f}%")
    print("Model SHA-256:", model_hash)
    print("Results saved to:", output_path)


if __name__ == "__main__":
    main()
