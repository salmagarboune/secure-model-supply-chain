import argparse
import hashlib
import json
import os
from pathlib import Path


def required_env(name):
    value = os.environ.get(name)
    if not value:
        raise SystemExit(f"Missing environment variable: {name}")
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--modelkit-tag", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    repository = required_env("GITHUB_REPOSITORY")
    commit = required_env("GITHUB_SHA")
    ref = required_env("GITHUB_REF")
    workflow_ref = required_env("GITHUB_WORKFLOW_REF")
    run_id = required_env("GITHUB_RUN_ID")
    run_attempt = required_env("GITHUB_RUN_ATTEMPT")

    manifest_path = Path("provenance/dataset_manifest.json")
    data_dir = Path("data/raw/FashionMNIST/raw")

    if not manifest_path.is_file():
        raise SystemExit("Dataset manifest not found.")

    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes.decode("utf-8-sig"))
    manifest_sha256 = hashlib.sha256(manifest_bytes).hexdigest()

    dependencies = [
        {
            "uri": f"git+https://github.com/{repository}.git@{commit}",
            "digest": {"gitCommit": commit}
        },
        {
            "uri": (
                f"https://github.com/{repository}/blob/"
                f"{commit}/provenance/dataset_manifest.json"
            ),
            "digest": {"sha256": manifest_sha256}
        }
    ]

    print("Verifying Fashion-MNIST files...")

    for entry in manifest["files"]:
        filename = entry["file"]
        path = data_dir / filename

        if not path.is_file():
            raise SystemExit(f"Missing dataset file: {filename}")

        actual_sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
        expected_sha256 = entry["sha256"].lower()

        if actual_sha256 != expected_sha256:
            raise SystemExit(f"SHA-256 mismatch: {filename}")

        expected_size = entry.get("size_bytes")
        if expected_size is not None and path.stat().st_size != expected_size:
            raise SystemExit(f"File size mismatch: {filename}")

        print(f"OK: {filename} | SHA-256 verified")

        dependencies.append({
            "uri": f"urn:fashion-mnist:raw:{filename}",
            "digest": {"sha256": actual_sha256}
        })
    for filename in [
        "artifacts/fashion_cnn.safetensors",
        "security/release_policy.json",
        "reports/sbom-input/requirements.txt",
        "reports/release-v1.2.0/sbom-ci.cdx.json",
        "reports/release-v1.2.0/trivy-ci.json",
        "reports/security_tests/model_validation.json"
    ]:
        path = Path(filename)

        if not path.is_file():
            raise SystemExit(
                f"Missing release dependency: {filename}"
            )

        dependencies.append({
            "uri": f"urn:modelkit:release-input:{filename}",
            "digest": {
                "sha256": hashlib.sha256(
                    path.read_bytes()
                ).hexdigest()
            }
        })
    predicate = {
        "buildDefinition": {
            "buildType": (
                f"https://github.com/{repository}/"
                "buildtypes/kitops-modelkit/v1"
            ),
            "externalParameters": {
                "repository": repository,
                "ref": ref,
                "workflow": workflow_ref,
                "modelkitTag": args.modelkit_tag
            },
            "internalParameters": {
                "kitopsVersion": "1.17.0"
            },
            "resolvedDependencies": dependencies
        },
        "runDetails": {
            "builder": {
                "id": "https://github.com/actions/runner"
            },
            "metadata": {
                "invocationId": (
                    f"https://github.com/{repository}/actions/runs/"
                    f"{run_id}/attempts/{run_attempt}"
                )
            },
            "byproducts": []
        }
    }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(predicate, indent=2),
        encoding="utf-8"
    )

    print("SLSA provenance predicate created:", output_path)
    print("Resolved dependencies:", len(dependencies))


if __name__ == "__main__":
    main()
