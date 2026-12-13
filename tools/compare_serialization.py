
import sys
import json
from pathlib import Path

import torch
from safetensors.torch import load_file

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "src"))

from model import FashionCNN
from data_loader import get_data_loaders


def main():

    original = FashionCNN()
    secure = FashionCNN()

    original.load_state_dict(
        torch.load(
            ROOT / "artifacts/fashion_cnn.pth",
            map_location="cpu",
            weights_only=True
        ),
        strict=True
    )

    secure.load_state_dict(
        load_file(
            str(ROOT / "artifacts/fashion_cnn.safetensors")
        ),
        strict=True
    )

    original.eval()
    secure.eval()

    _, _, test_loader = get_data_loaders()

    total = 0
    original_correct = 0
    secure_correct = 0
    mismatches = 0
    max_difference = 0.0

    with torch.inference_mode():

        for images, labels in test_loader:

            original_logits = original(images)
            secure_logits = secure(images)

            original_predictions = original_logits.argmax(dim=1)
            secure_predictions = secure_logits.argmax(dim=1)

            total += labels.size(0)

            original_correct += (
                original_predictions == labels
            ).sum().item()

            secure_correct += (
                secure_predictions == labels
            ).sum().item()

            mismatches += (
                original_predictions != secure_predictions
            ).sum().item()

            difference = (
                original_logits - secure_logits
            ).abs().max().item()

            max_difference = max(
                max_difference,
                difference
            )

    results = {
        "test_samples": total,
        "original_accuracy": 100 * original_correct / total,
        "safetensors_accuracy": 100 * secure_correct / total,
        "prediction_mismatches": mismatches,
        "prediction_agreement_percent": (
            100 * (total - mismatches) / total
        ),
        "maximum_logit_difference": max_difference,
        "prediction_equivalence": mismatches == 0
    }

    report_path = (
        ROOT
        / "reports/serialization/prediction_comparison.json"
    )

    report_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    report_path.write_text(
        json.dumps(results, indent=4),
        encoding="utf-8"
    )

    print(json.dumps(results, indent=4))

    if mismatches != 0 or max_difference > 1e-6:
        raise RuntimeError("Model equivalence test failed")

    print("\nFull dataset equivalence: PASSED")


if __name__ == "__main__":
    main()
