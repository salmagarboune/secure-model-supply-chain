
# Étape 7 — Entraînement d'un modèle sur des labels empoisonnés

from pathlib import Path
import sys
import json
import random

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, random_split
from torchvision import datasets, transforms

# Chemins du projet
PROJECT_ROOT = Path(__file__).resolve().parents[2]
SRC_DIR = PROJECT_ROOT / "src"
DATA_DIR = PROJECT_ROOT / "data" / "raw"
OUTPUT_DIR = PROJECT_ROOT / "experiments" / "data_poisoning"

sys.path.insert(0, str(SRC_DIR))
from model import FashionCNN

# Paramètres identiques à l'entraînement initial
SEED = 42
POISON_SEED = 2026
EPOCHS = 5
LEARNING_RATE = 0.001
BATCH_SIZE = 64
VALIDATION_SIZE = 6000
POISON_RATE = 0.20

def evaluate(model, loader, criterion, device):
    model.eval()
    total_loss = 0.0
    correct = 0
    total = 0

    with torch.no_grad():
        for images, labels in loader:
            images = images.to(device)
            labels = labels.to(device)

            outputs = model(images)
            loss = criterion(outputs, labels)

            total_loss += loss.item()
            predictions = outputs.argmax(dim=1)
            correct += (predictions == labels).sum().item()
            total += labels.size(0)

    return total_loss / len(loader), 100 * correct / total


def main():
    torch.manual_seed(SEED)
    random.seed(SEED)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    device = torch.device("cpu")

    print("Chargement de Fashion-MNIST...")
    transform = transforms.ToTensor()

    full_train_dataset = datasets.FashionMNIST(
        root=str(DATA_DIR),
        train=True,
        download=False,
        transform=transform
    )

    test_dataset = datasets.FashionMNIST(
        root=str(DATA_DIR),
        train=False,
        download=False,
        transform=transform
    )

    train_size = len(full_train_dataset) - VALIDATION_SIZE
    generator = torch.Generator().manual_seed(SEED)

    train_dataset, validation_dataset = random_split(
        full_train_dataset,
        [train_size, VALIDATION_SIZE],
        generator=generator
    )

    # Copie indépendante des labels : les données sur disque restent intactes.
    original_targets = full_train_dataset.targets.clone()
    poisoned_targets = original_targets.clone()

    # Sélection de 20 % des seuls indices d'entraînement.
    poison_count = int(len(train_dataset) * POISON_RATE)
    poison_generator = torch.Generator().manual_seed(POISON_SEED)

    selected_positions = torch.randperm(
        len(train_dataset),
        generator=poison_generator
    )[:poison_count]

    selected_indices = torch.tensor(
    [train_dataset.indices[int(pos)] for pos in selected_positions],
    dtype=torch.long
    )

    # Label flipping : chaque label sélectionné devient (label + 1) modulo 10.
    poisoned_targets[selected_indices] = (
        original_targets[selected_indices] + 1
    ) % 10

    # On remplace les labels uniquement dans la copie en mémoire.
    full_train_dataset.targets = poisoned_targets

    # Vérification du nombre de labels modifiés.
    actual_changes = int(
        (poisoned_targets[selected_indices] !=
         original_targets[selected_indices]).sum().item()
    )

    print(f"Images d'entraînement : {len(train_dataset)}")
    print(f"Images de validation : {len(validation_dataset)}")
    print(f"Images de test : {len(test_dataset)}")
    print(f"Labels volontairement modifiés : {actual_changes}")
    print(f"Taux d'empoisonnement : {100 * actual_changes / len(train_dataset):.2f}%")

    train_loader = DataLoader(
        train_dataset, batch_size=BATCH_SIZE, shuffle=True
    )
    validation_loader = DataLoader(
        validation_dataset, batch_size=BATCH_SIZE, shuffle=False
    )
    test_loader = DataLoader(
        test_dataset, batch_size=BATCH_SIZE, shuffle=False
    )

    model = FashionCNN().to(device)
    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=LEARNING_RATE)

    history = {
        "train_loss": [],
        "train_accuracy_on_poisoned_labels": [],
        "validation_loss": [],
        "validation_accuracy": []
    }

    best_validation_accuracy = 0.0
    model_path = OUTPUT_DIR / "fashion_cnn_poisoned.pth"

    for epoch in range(EPOCHS):
        model.train()
        running_loss = 0.0
        correct = 0
        total = 0

        for images, labels in train_loader:
            images = images.to(device)
            labels = labels.to(device)

            optimizer.zero_grad()
            outputs = model(images)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()

            running_loss += loss.item()
            predictions = outputs.argmax(dim=1)
            correct += (predictions == labels).sum().item()
            total += labels.size(0)

        train_loss = running_loss / len(train_loader)
        train_accuracy = 100 * correct / total

        validation_loss, validation_accuracy = evaluate(
            model, validation_loader, criterion, device
        )

        history["train_loss"].append(train_loss)
        history["train_accuracy_on_poisoned_labels"].append(train_accuracy)
        history["validation_loss"].append(validation_loss)
        history["validation_accuracy"].append(validation_accuracy)

        print(f"\nEpoch [{epoch + 1}/{EPOCHS}]")
        print(f"Train Loss : {train_loss:.4f}")
        print(f"Train Accuracy (labels empoisonnés) : {train_accuracy:.2f}%")
        print(f"Validation Loss : {validation_loss:.4f}")
        print(f"Validation Accuracy (labels propres) : {validation_accuracy:.2f}%")

        if validation_accuracy > best_validation_accuracy:
            best_validation_accuracy = validation_accuracy
            torch.save(model.state_dict(), model_path)
            print("Meilleur modèle expérimental sauvegardé.")

    # Évaluation finale sur le jeu de test propre.
    best_model = FashionCNN().to(device)
    best_model.load_state_dict(
        torch.load(model_path, map_location=device, weights_only=True)
    )

    test_loss, test_accuracy = evaluate(
        best_model, test_loader, criterion, device
    )

    history_path = OUTPUT_DIR / "poisoned_training_history.json"
    with open(history_path, "w", encoding="utf-8") as file:
        json.dump(history, file, indent=4)

    metadata = {
        "attack": "Label flipping",
        "poison_rate": POISON_RATE,
        "poisoned_labels": actual_changes,
        "training_samples": len(train_dataset),
        "validation_samples": len(validation_dataset),
        "test_samples": len(test_dataset),
        "epochs": EPOCHS,
        "learning_rate": LEARNING_RATE,
        "optimizer": "Adam",
        "seed": SEED,
        "poison_seed": POISON_SEED,
        "test_loss": test_loss,
        "test_accuracy": test_accuracy
    }

    metadata_path = OUTPUT_DIR / "poisoning_metadata.json"
    with open(metadata_path, "w", encoding="utf-8") as file:
        json.dump(metadata, file, indent=4)

    print("\n========== RÉSULTAT FINAL ==========")
    print(f"Test Loss : {test_loss:.4f}")
    print(f"Test Accuracy : {test_accuracy:.2f}%")
    print(f"Modèle : {model_path}")
    print(f"Historique : {history_path}")
    print(f"Métadonnées : {metadata_path}")


if __name__ == "__main__":
    main()
