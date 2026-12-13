
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

MANIFEST = ROOT / "provenance/dataset_manifest.json"
DATA_DIR = ROOT / "data/raw/FashionMNIST/raw"

EXPECTED_FILES = {
    "train-images-idx3-ubyte",
    "train-labels-idx1-ubyte",
    "t10k-images-idx3-ubyte",
    "t10k-labels-idx1-ubyte"
}


def main():

    manifest = json.loads(
        MANIFEST.read_text(encoding="utf-8-sig")
    )

    entries = manifest["files"]

    names = [entry["file"] for entry in entries]

    if len(names) != 4 or set(names) != EXPECTED_FILES:
        raise SystemExit("Invalid dataset manifest")

    for entry in entries:

        path = DATA_DIR / entry["file"]

        if not path.is_file():
            raise SystemExit(f"Missing dataset file: {path}")

        actual_size = path.stat().st_size

        actual_hash = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()

        if actual_size != entry["size_bytes"]:
            raise SystemExit(
                f"Dataset size mismatch: {path.name}"
            )

        if actual_hash.lower() != entry["sha256"].lower():
            raise SystemExit(
                f"Dataset SHA-256 mismatch: {path.name}"
            )

        print(f"[PASS] {path.name}")

    print("DATASET INTEGRITY VALIDATION PASSED")


if __name__ == "__main__":
    main()
