from pathlib import Path
import torch
from torchvision import datasets, transforms
from torch.utils.data import DataLoader, random_split

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data" / "raw"

BATCH_SIZE = 64
VALIDATION_SIZE = 6000
RANDOM_SEED = 42


def get_data_loaders():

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

    generator = torch.Generator().manual_seed(RANDOM_SEED)

    train_dataset, validation_dataset = random_split(
        full_train_dataset,
        [train_size, VALIDATION_SIZE],
        generator=generator
    )

    train_loader = DataLoader(
        train_dataset,
        batch_size=BATCH_SIZE,
        shuffle=True
    )

    validation_loader = DataLoader(
        validation_dataset,
        batch_size=BATCH_SIZE,
        shuffle=False
    )

    test_loader = DataLoader(
        test_dataset,
        batch_size=BATCH_SIZE,
        shuffle=False
    )

    return train_loader, validation_loader, test_loader


if __name__ == "__main__":
    import torch

    train_loader, validation_loader, test_loader = get_data_loaders()

    images, labels = next(iter(train_loader))

    print("Vérification des DataLoaders")
    print("----------------------------")
    print("Images d'entraînement :", len(train_loader.dataset))
    print("Images de validation :", len(validation_loader.dataset))
    print("Images de test :", len(test_loader.dataset))
    print("Taille d'un batch :", images.shape)
    print("Taille des labels :", labels.shape)
    print("Valeur minimale des pixels :", images.min().item())
    print("Valeur maximale des pixels :", images.max().item())
