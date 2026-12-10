from pathlib import Path
import matplotlib.pyplot as plt
from torchvision import datasets
from collections import Counter

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data" / "raw"
REPORT_DIR = PROJECT_ROOT / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

CLASSES = [
    "T-shirt/top", "Trouser", "Pullover", "Dress", "Coat",
    "Sandal", "Shirt", "Sneaker", "Bag", "Ankle boot"
]

def main():
    dataset = datasets.FashionMNIST(
        root=str(DATA_DIR),
        train=True,
        download=False
    )

    # Distribution des classes
    labels = dataset.targets.tolist()
    counts = Counter(labels)

    print("Distribution des classes :")
    for label, name in enumerate(CLASSES):
        print(f"{name}: {counts[label]} images")

    # Visualisation : une image par classe
    fig, axes = plt.subplots(2, 5, figsize=(12, 6))

    for label, ax in enumerate(axes.flat):
        index = labels.index(label)
        image, target = dataset[index]

        ax.imshow(image, cmap="gray")
        ax.set_title(CLASSES[target])
        ax.axis("off")

    plt.suptitle("Exemples du dataset Fashion-MNIST")
    plt.tight_layout()

    image_path = REPORT_DIR / "fashion_mnist_samples.png"
    plt.savefig(image_path, dpi=150)
    plt.close()

    # Graphique de distribution
    plt.figure(figsize=(10, 5))
    plt.bar(
        CLASSES,
        [counts[i] for i in range(10)]
    )
    plt.title("Distribution des classes - Fashion-MNIST")
    plt.xlabel("Classe")
    plt.ylabel("Nombre d'images")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()

    distribution_path = REPORT_DIR / "class_distribution.png"
    plt.savefig(distribution_path, dpi=150)
    plt.close()

    print("\nVisualisations enregistrées :")
    print(image_path)
    print(distribution_path)

if __name__ == "__main__":
    main()
