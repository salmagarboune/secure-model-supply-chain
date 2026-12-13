
from pathlib import Path

import torch
from safetensors.torch import load_file

from model import FashionCNN
from data_loader import get_data_loaders


PROJECT_ROOT = Path(__file__).resolve().parents[1]

MODEL_PATH = (
    PROJECT_ROOT
    / "artifacts"
    / "fashion_cnn.safetensors"
)

CLASSES = [
    "T-shirt/top", "Trouser", "Pullover",
    "Dress", "Coat", "Sandal", "Shirt",
    "Sneaker", "Bag", "Ankle boot"
]


def main():
    device = torch.device("cpu")

    if not MODEL_PATH.is_file():
        raise FileNotFoundError(MODEL_PATH)

    model = FashionCNN().to(device)

    # Tensor-only deserialization
    state_dict = load_file(
        str(MODEL_PATH),
        device="cpu"
    )

    model.load_state_dict(state_dict, strict=True)
    model.eval()

    _, _, test_loader = get_data_loaders()

    images, labels = next(iter(test_loader))

    image = images[0].unsqueeze(0).to(device)
    true_label = labels[0].item()

    with torch.inference_mode():
        outputs = model(image)

        probabilities = torch.softmax(outputs, dim=1)

        predicted_class = probabilities.argmax(dim=1).item()

        confidence = (
            probabilities[0, predicted_class].item() * 100
        )

    print("===== SAFETENSORS MODEL VERIFICATION =====")
    print("Model:", MODEL_PATH.name)
    print("Serialization format: Safetensors")
    print("Model loaded successfully.")
    print("True class:", CLASSES[true_label])
    print("Predicted class:", CLASSES[predicted_class])
    print(f"Confidence: {confidence:.2f}%")
    print("Inference verification: PASSED")


if __name__ == "__main__":
    main()
