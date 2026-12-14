
import json
from urllib.request import Request, urlopen

from torchvision import datasets, transforms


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


dataset = datasets.FashionMNIST(
    root="data/raw",
    train=False,
    download=False,
    transform=transforms.ToTensor()
)

image, label = dataset[0]

payload = {
    "id": "fashion-test-001",
    "inputs": [
        {
            "name": "image",
            "shape": [1, 1, 28, 28],
            "datatype": "FP32",
            "data": image.flatten().tolist()
        }
    ]
}

request = Request(
    "http://localhost:8080/v2/models/fashion-cnn/infer",
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST"
)

with urlopen(request, timeout=30) as response:
    result = json.load(response)

probabilities = result["outputs"][0]["data"]

prediction = max(
    range(len(probabilities)),
    key=lambda i: probabilities[i]
)

print("===== INFERENCE API TEST =====")
print("Expected:", CLASSES[label])
print("Predicted:", CLASSES[prediction])
print(f"Confidence: {probabilities[prediction] * 100:.2f}%")
print(json.dumps(result, indent=2))

assert prediction == label

print("INFERENCE TEST PASSED")
