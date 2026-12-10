from pathlib import Path
from torchvision import datasets

# Racine du projet
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Répertoire de stockage du dataset
DATA_DIR = PROJECT_ROOT / "data" / "raw"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Noms des 10 classes
CLASSES = [
    "T-shirt/top",
    "Trouser",
    "Pullover",
    "Dress",
    "Coat",
    "Sandal",
    "Shirt",
    "Sneaker",
    "Bag",
    "Ankle boot"
]

def main():
    print("Téléchargement de Fashion-MNIST...")

    train_dataset = datasets.FashionMNIST(
        root=str(DATA_DIR),
        train=True,
        download=True
    )

    test_dataset = datasets.FashionMNIST(
        root=str(DATA_DIR),
        train=False,
        download=True
    )

    print("\nDataset téléchargé avec succès.")
    print(f"Images d'entraînement : {len(train_dataset)}")
    print(f"Images de test : {len(test_dataset)}")
    print(f"Dimensions des images : {train_dataset.data.shape[1:]}")

    print("\nClasses :")
    for index, name in enumerate(CLASSES):
        print(f"{index}: {name}")

if __name__ == "__main__":
    main()
