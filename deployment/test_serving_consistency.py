
import sys
import json
from pathlib import Path
from urllib.request import Request, urlopen

import torch
from torchvision import datasets, transforms
from safetensors.torch import load_file

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "src"))

from model import FashionCNN


API_URL = (
    "http://localhost:8080/v2/models/fashion-cnn/infer"
)

SAMPLES = 100
BATCH_SIZE = 16

torch.set_num_threads(1)

model = FashionCNN()

model.load_state_dict(
    load_file(
        str(ROOT / "artifacts/fashion_cnn.safetensors")
    ),
    strict=True
)

model.eval()

dataset = datasets.FashionMNIST(
    root=str(ROOT / "data/raw"),
    train=False,
    download=False,
    transform=transforms.ToTensor()
)

local_correct = 0
api_correct = 0
mismatches = 0
max_difference = 0.0

for start in range(0, SAMPLES, BATCH_SIZE):

    end = min(start + BATCH_SIZE, SAMPLES)

    samples = [dataset[i] for i in range(start, end)]

    images = torch.stack(
        [image for image, _ in samples]
    )

    labels = torch.tensor(
        [label for _, label in samples]
    )

    with torch.inference_mode():

        local_probs = torch.softmax(
            model(images),
            dim=1
        )

    payload = {
        "id": f"batch-{start}",
        "inputs": [
            {
                "name": "image",
                "shape": list(images.shape),
                "datatype": "FP32",
                "data": images.flatten().tolist()
            }
        ]
    }

    request = Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json"
        },
        method="POST"
    )

    with urlopen(request, timeout=60) as response:
        result = json.load(response)

    api_probs = torch.tensor(
        result["outputs"][0]["data"]
    ).reshape(len(samples), 10)

    if not torch.isfinite(api_probs).all():
        raise RuntimeError("Invalid API probabilities")

    local_predictions = local_probs.argmax(dim=1)
    api_predictions = api_probs.argmax(dim=1)

    local_correct += (
        local_predictions == labels
    ).sum().item()

    api_correct += (
        api_predictions == labels
    ).sum().item()

    mismatches += (
        local_predictions != api_predictions
    ).sum().item()

    difference = (
        local_probs - api_probs
    ).abs().max().item()

    max_difference = max(
        max_difference,
        difference
    )

    print(f"Processed {end}/{SAMPLES} images")


passed = (
    mismatches == 0
    and max_difference <= 1e-5
)

report = {
    "test_samples": SAMPLES,
    "local_accuracy": 100 * local_correct / SAMPLES,
    "api_accuracy": 100 * api_correct / SAMPLES,
    "prediction_mismatches": mismatches,
    "prediction_agreement_percent": (
        100 * (SAMPLES - mismatches) / SAMPLES
    ),
    "maximum_probability_difference": max_difference,
    "passed": passed
}

output = (
    ROOT / "reports/deployment/serving_consistency.json"
)

output.parent.mkdir(
    parents=True,
    exist_ok=True
)

output.write_text(
    json.dumps(report, indent=4),
    encoding="utf-8"
)

print("\n===== SERVING CONSISTENCY RESULTS =====")
print(json.dumps(report, indent=4))

if not passed:
    raise SystemExit("SERVING CONSISTENCY FAILED")

print("SERVING CONSISTENCY PASSED")
