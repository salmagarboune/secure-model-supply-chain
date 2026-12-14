from pathlib import Path
import torch
import torch.nn as nn
import torch.optim as optim
import json
from safetensors.torch import save_file
from model import FashionCNN
from data_loader import get_data_loaders

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ARTIFACT_DIR = PROJECT_ROOT / "artifacts"
REPORT_DIR = PROJECT_ROOT / "reports"

ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
REPORT_DIR.mkdir(parents=True, exist_ok=True)

EPOCHS = 5
LEARNING_RATE = 0.001


def train_one_epoch(model, loader, criterion, optimizer, device):
    model.train()

    running_loss = 0.0
    correct = 0
    total = 0

    for images, labels in loader:
        images = images.to(device)
        labels = labels.to(device)

        optimizer.zero_grad()

        outputs = model(images)
        loss = criterion(outputs, labels)

        loss.backward()
        optimizer.step()

        running_loss += loss.item()
        predictions = outputs.argmax(dim=1)

        total += labels.size(0)
        correct += (predictions == labels).sum().item()

    epoch_loss = running_loss / len(loader)
    epoch_accuracy = 100 * correct / total

    return epoch_loss, epoch_accuracy


def evaluate(model, loader, criterion, device):
    model.eval()

    running_loss = 0.0
    correct = 0
    total = 0

    with torch.no_grad():
        for images, labels in loader:
            images = images.to(device)
            labels = labels.to(device)

            outputs = model(images)
            loss = criterion(outputs, labels)

            running_loss += loss.item()
            predictions = outputs.argmax(dim=1)

            total += labels.size(0)
            correct += (predictions == labels).sum().item()

    loss = running_loss / len(loader)
    accuracy = 100 * correct / total

    return loss, accuracy


def main():
    torch.manual_seed(42)

    device = torch.device("cpu")
    print(f"Device utilisé : {device}")

    train_loader, validation_loader, test_loader = get_data_loaders()

    print(f"Images d'entraînement : {len(train_loader.dataset)}")
    print(f"Images de validation : {len(validation_loader.dataset)}")
    print("Le jeu de test est réservé à l'évaluation finale.")

    model = FashionCNN().to(device)

    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(
        model.parameters(),
        lr=LEARNING_RATE
    )

    history = {
        "train_loss": [],
        "train_accuracy": [],
        "validation_loss": [],
        "validation_accuracy": []
    }

    best_validation_accuracy = 0.0

    for epoch in range(EPOCHS):

        train_loss, train_accuracy = train_one_epoch(
            model, train_loader, criterion, optimizer, device
        )

        validation_loss, validation_accuracy = evaluate(
            model, validation_loader, criterion, device
        )

        history["train_loss"].append(train_loss)
        history["train_accuracy"].append(train_accuracy)
        history["validation_loss"].append(validation_loss)
        history["validation_accuracy"].append(validation_accuracy)

        print(f"\nEpoch [{epoch + 1}/{EPOCHS}]")
        print(f"Train Loss: {train_loss:.4f}")
        print(f"Train Accuracy: {train_accuracy:.2f}%")
        print(f"Validation Loss: {validation_loss:.4f}")
        print(f"Validation Accuracy: {validation_accuracy:.2f}%")

        if validation_accuracy > best_validation_accuracy:
            best_validation_accuracy = validation_accuracy

            model_path = ARTIFACT_DIR / "fashion_cnn.safetensors"

            weights = {
                name: tensor.detach().cpu().contiguous()
                for name, tensor in model.state_dict().items()
            }

            save_file(
                weights,
                str(model_path),
                metadata={
                    "framework": "PyTorch",
                    "architecture": "FashionCNN",
                    "dataset": "Fashion-MNIST",
                    "epoch": str(epoch + 1),
                    "validation_accuracy": str(validation_accuracy),
                    "seed": "42"
                }
            )

            print("Meilleur modèle sauvegardé.")

    history_path = REPORT_DIR / "training_history.json"

    with open(history_path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=4)

    print("\nEntraînement terminé.")
    print(f"Meilleure accuracy de validation : {best_validation_accuracy:.2f}%")
    print(f"Modèle sauvegardé : {ARTIFACT_DIR / 'fashion_cnn.safetensors'}")
    print(f"Historique sauvegardé : {history_path}")


if __name__ == "__main__":
    main()
