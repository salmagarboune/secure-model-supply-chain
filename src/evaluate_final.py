from pathlib import Path
import torch
import torch.nn as nn
import json

from model import FashionCNN
from data_loader import get_data_loaders

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = PROJECT_ROOT / "artifacts" / "fashion_cnn.pth"
REPORT_DIR = PROJECT_ROOT / "reports"

def main():
    device = torch.device("cpu")

    _, _, test_loader = get_data_loaders()

    model = FashionCNN().to(device)

    state_dict = torch.load(
        MODEL_PATH,
        map_location=device,
        weights_only=True
    )

    model.load_state_dict(state_dict)
    model.eval()

    criterion = nn.CrossEntropyLoss()

    total_loss = 0.0
    correct = 0
    total = 0

    with torch.no_grad():
        for images, labels in test_loader:
            images = images.to(device)
            labels = labels.to(device)

            outputs = model(images)
            loss = criterion(outputs, labels)

            total_loss += loss.item()
            predictions = outputs.argmax(dim=1)

            total += labels.size(0)
            correct += (predictions == labels).sum().item()

    test_loss = total_loss / len(test_loader)
    test_accuracy = 100 * correct / total

    results = {
        "test_loss": test_loss,
        "test_accuracy": test_accuracy,
        "test_samples": total
    }

    output_path = REPORT_DIR / "final_evaluation.json"

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=4)

    print("ÉVALUATION FINALE")
    print("-----------------")
    print("Nombre d'images testées :", total)
    print(f"Test Loss : {test_loss:.4f}")
    print(f"Test Accuracy : {test_accuracy:.2f}%")
    print(f"Résultats sauvegardés : {output_path}")

if __name__ == "__main__":
    main()
