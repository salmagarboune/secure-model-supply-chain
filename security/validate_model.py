
import hashlib
import json
import math
import sys
from pathlib import Path

import torch
from safetensors.torch import load_file


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "src"))

from model import FashionCNN


MODEL_PATH = ROOT / "artifacts/fashion_cnn.safetensors"

POLICY_PATH = ROOT / "security/release_policy.json"

METRICS_PATH = (
    ROOT / "reports/serialization/safetensors_evaluation.json"
)

REPORT_PATH = (
    ROOT / "reports/security_tests/model_validation.json"
)


def main():

    checks = {}
    error = None
    model_hash = None
    accuracy = None

    try:

        policy = json.loads(
            POLICY_PATH.read_text(encoding="utf-8-sig")
        )["model"]

        checks["model_exists"] = MODEL_PATH.is_file()

        if not checks["model_exists"]:
            raise ValueError("Model file is missing")

        checks["approved_format"] = (
            MODEL_PATH.suffix
            == "." + policy["allowed_format"]
        )

        checks["file_size_allowed"] = (
            0 < MODEL_PATH.stat().st_size
            <= policy["maximum_file_size_bytes"]
        )

        if not all(checks.values()):
            raise ValueError("Invalid artifact format or size")

        model_hash = hashlib.sha256(
            MODEL_PATH.read_bytes()
        ).hexdigest()

        weights = load_file(
            str(MODEL_PATH),
            device="cpu"
        )

        checks["safetensors_load"] = True

        checks["tensor_count"] = (
            len(weights)
            == policy["expected_tensor_count"]
        )

        checks["parameter_count"] = (
            sum(t.numel() for t in weights.values())
            == policy["expected_parameter_count"]
        )

        checks["finite_weights"] = (
            not policy["require_finite_weights"]
            or all(
                torch.isfinite(t).all().item()
                for t in weights.values()
            )
        )

        model = FashionCNN()
        expected = model.state_dict()

        checks["tensor_schema"] = (
            weights.keys() == expected.keys()
            and all(
                weights[name].shape == expected[name].shape
                and weights[name].dtype == expected[name].dtype
                for name in expected
            )
        )

        if not all(checks.values()):
            raise ValueError("Tensor validation failed")

        model.load_state_dict(weights, strict=True)

        checks["architecture_compatible"] = True

        model.eval()

        with torch.inference_mode():
            outputs = model(
                torch.zeros(1, 1, 28, 28)
            )

        checks["valid_output"] = (
            outputs.shape == (1, 10)
            and torch.isfinite(outputs).all().item()
        )

        metrics = json.loads(
            METRICS_PATH.read_text(encoding="utf-8-sig")
        )

        accuracy = float(metrics["test_accuracy"])

        checks["accuracy_threshold"] = (
            math.isfinite(accuracy)
            and policy["minimum_test_accuracy"]
            <= accuracy <= 100
        )

        checks["expected_test_samples"] = (
            metrics["test_samples"]
            == policy["expected_test_samples"]
        )

        checks["metrics_model_hash_match"] = (
            not policy["require_sha256_match"]
            or model_hash == metrics["model_sha256"]
        )

    except Exception as exc:
        error = str(exc)

    passed = (
        error is None
        and bool(checks)
        and all(checks.values())
    )

    report = {
        "model": MODEL_PATH.name,
        "model_sha256": model_hash,
        "test_accuracy": accuracy,
        "checks": checks,
        "error": error,
        "passed": passed
    }

    REPORT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    REPORT_PATH.write_text(
        json.dumps(report, indent=4, allow_nan=False),
        encoding="utf-8"
    )

    print("\n===== MODEL SECURITY VALIDATION =====")

    for name, result in checks.items():
        status = "PASS" if result else "FAIL"
        print(f"[{status}] {name}")

    if accuracy is not None:
        print(f"\nTest accuracy: {accuracy:.2f}%")

    print("SHA-256:", model_hash)

    if error:
        print("Error:", error)

    print("Report:", REPORT_PATH)

    if not passed:
        print("\nRELEASE DENIED")
        sys.exit(1)

    print("\nMODEL VALIDATION PASSED")
    sys.exit(0)


if __name__ == "__main__":
    main()
