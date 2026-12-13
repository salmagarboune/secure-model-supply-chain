
import hashlib
import json
import time
from pathlib import Path

import torch
from safetensors.torch import save_file, load_file


ROOT = Path(__file__).resolve().parents[1]

SOURCE = ROOT / "artifacts/fashion_cnn.pth"
DESTINATION = ROOT / "artifacts/fashion_cnn.safetensors"
REPORT = ROOT / "reports/serialization/conversion_report.json"


def sha256(path):
    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(65536), b""):
            digest.update(chunk)

    return digest.hexdigest()


def main():

    if not SOURCE.is_file():
        raise FileNotFoundError(SOURCE)

    original_hash = sha256(SOURCE)

    print("===== MODEL CONVERSION =====")
    print("Source:", SOURCE.name)

    # Load only the trusted original checkpoint.
    start = time.perf_counter()

    state_dict = torch.load(
        SOURCE,
        map_location="cpu",
        weights_only=True
    )

    pth_load_time = time.perf_counter() - start

    if not isinstance(state_dict, dict):
        raise ValueError("Expected a state dictionary")

    if not all(
        isinstance(key, str)
        and isinstance(value, torch.Tensor)
        for key, value in state_dict.items()
    ):
        raise ValueError("Unexpected checkpoint contents")

    weights = {
        key: value.detach().cpu().contiguous()
        for key, value in state_dict.items()
    }

    save_file(
        weights,
        str(DESTINATION),
        metadata={
            "framework": "PyTorch",
            "architecture": "FashionCNN",
            "dataset": "Fashion-MNIST",
            "source_sha256": original_hash
        }
    )

    start = time.perf_counter()

    converted_weights = load_file(
        str(DESTINATION),
        device="cpu"
    )

    safetensors_load_time = time.perf_counter() - start

    # Verify tensor equivalence.
    if weights.keys() != converted_weights.keys():
        raise ValueError("Tensor names do not match")

    for name in weights:

        original = weights[name]
        converted = converted_weights[name]

        if original.shape != converted.shape:
            raise ValueError(f"Shape mismatch: {name}")

        if original.dtype != converted.dtype:
            raise ValueError(f"Type mismatch: {name}")

        if not torch.equal(original, converted):
            raise ValueError(f"Value mismatch: {name}")

    if sha256(SOURCE) != original_hash:
        raise RuntimeError("Original model was modified")

    report = {
        "original_format": "pth",
        "converted_format": "safetensors",
        "original_size_bytes": SOURCE.stat().st_size,
        "converted_size_bytes": DESTINATION.stat().st_size,
        "original_sha256": original_hash,
        "converted_sha256": sha256(DESTINATION),
        "original_load_time_seconds": pth_load_time,
        "converted_load_time_seconds": safetensors_load_time,
        "tensor_count": len(weights),
        "tensor_element_count": sum(
            tensor.numel() for tensor in weights.values()
        ),
        "tensor_equivalence": True,
        "original_model_preserved": True
    }

    REPORT.parent.mkdir(parents=True, exist_ok=True)

    REPORT.write_text(
        json.dumps(report, indent=4),
        encoding="utf-8"
    )

    print(json.dumps(report, indent=4))

    print("\nTensor equivalence: PASSED")
    print("Original model preserved: PASSED")
    print("Conversion completed successfully.")
    print("Report saved to:", REPORT)


if __name__ == "__main__":
    main()
