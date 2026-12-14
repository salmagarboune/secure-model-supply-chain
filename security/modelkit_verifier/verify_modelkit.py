from __future__ import annotations

import argparse
import base64
import json
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_CONFIG = (
    Path(__file__).resolve().parent
    / "release-config.json"
)

def load_config(path):

    config = json.loads(
        Path(path).read_text(encoding="utf-8-sig")
    )

    required = [
        "image",
        "version",
        "digest",
        "expected_commit",
        "expected_identity",
        "expected_issuer",
        "expected_repository",
        "expected_workflow",
        "expected_predicate",
        "expected_kitops_version",
        "expected_model_sha256"
    ]

    for field in required:

        if not isinstance(config.get(field), str):
            raise ValueError(
                f"Missing release configuration: {field}"
            )

        if not config[field].strip():
            raise ValueError(
                f"Empty release configuration: {field}"
            )

    if not re.fullmatch(
        r"sha256:[a-f0-9]{64}",
        config["digest"]
    ):
        raise ValueError("Invalid OCI digest")

    if not re.fullmatch(
        r"[a-f0-9]{40}",
        config["expected_commit"]
    ):
        raise ValueError("Invalid Git commit")

    if not re.fullmatch(
        r"[a-f0-9]{64}",
        config["expected_model_sha256"]
    ):
        raise ValueError("Invalid model SHA-256")

    return config


def image_reference(config):

    return (
        f"{config['image']}@{config['digest']}"
    )


def run_command(command, wsl_distro=None):

    if wsl_distro:
        command = [
            "wsl",
            "-d",
            wsl_distro,
            "--",
            *command
        ]

    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed: {command[0]}\n"
            f"{result.stderr}"
        )

    return result.stdout


def verify_signature(config, wsl_distro=None):

    run_command(
        [
            "cosign",
            "verify",
            image_reference(config),
            "--certificate-identity="
            + config["expected_identity"],
            "--certificate-oidc-issuer="
            + config["expected_issuer"]
        ],
        wsl_distro
    )

    print("[PASS] Cosign signature")


def extract_attestations(output):

    decoder = json.JSONDecoder()
    remaining = output.strip()
    statements = []

    while remaining:

        envelope, end = decoder.raw_decode(
            remaining
        )

        remaining = remaining[end:].strip()

        envelopes = (
            envelope
            if isinstance(envelope, list)
            else [envelope]
        )

        for item in envelopes:

            payload = base64.b64decode(
                item["payload"],
                validate=True
            )

            statements.append(
                json.loads(payload.decode("utf-8"))
            )

    if not statements:
        raise ValueError("No attestations found")

    return statements


def validate_provenance(statement, config):

    if (
        statement.get("predicateType")
        != config["expected_predicate"]
    ):
        raise ValueError("Unexpected predicate type")

    expected_digest = config["digest"].removeprefix(
        "sha256:"
    )

    subjects = statement.get("subject", [])

    if not any(
        subject.get("name") == config["image"]
        and subject.get("digest", {}).get("sha256")
        == expected_digest
        for subject in subjects
    ):
        raise ValueError("Attestation subject mismatch")

    predicate = statement.get("predicate", {})

    build = predicate.get("buildDefinition", {})

    external = build.get("externalParameters", {})

    internal = build.get("internalParameters", {})

    checks = {
        "repository": (
            external.get("repository"),
            config["expected_repository"]
        ),
        "ref": (
            external.get("ref"),
            "refs/heads/main"
        ),
        "workflow": (
            external.get("workflow"),
            config["expected_workflow"]
        ),
        "modelkitTag": (
            external.get("modelkitTag"),
            config["version"]
        ),
        "kitopsVersion": (
            internal.get("kitopsVersion"),
            config["expected_kitops_version"]
        )
    }

    for name, (actual, expected) in checks.items():

        if actual != expected:
            raise ValueError(
                f"Provenance mismatch: {name}"
            )

    dependencies = build.get(
        "resolvedDependencies", []
    )

    expected_git_uri = (
        "git+https://github.com/"
        + config["expected_repository"]
        + ".git@"
        + config["expected_commit"]
    )

    if not any(
        dependency.get("uri") == expected_git_uri
        and dependency.get("digest", {}).get(
            "gitCommit"
        ) == config["expected_commit"]
        for dependency in dependencies
    ):
        raise ValueError("Git commit mismatch")

    model_uri = (
        "urn:modelkit:release-input:"
        "artifacts/fashion_cnn.safetensors"
    )

    if not any(
        dependency.get("uri") == model_uri
        and dependency.get("digest", {}).get(
            "sha256"
        ) == config["expected_model_sha256"]
        for dependency in dependencies
    ):
        raise ValueError("Model SHA-256 mismatch")

    return True


def verify_provenance(config, wsl_distro=None):

    output = run_command(
        [
            "cosign",
            "verify-attestation",
            "--type",
            "slsaprovenance1",
            image_reference(config),
            "--certificate-identity="
            + config["expected_identity"],
            "--certificate-oidc-issuer="
            + config["expected_issuer"],
            "-o",
            "json"
        ],
        wsl_distro
    )

    statements = extract_attestations(output)

    errors = []

    for statement in statements:

        try:
            validate_provenance(
                statement,
                config
            )

            print("[PASS] SLSA provenance")
            print("[PASS] Approved Git commit")
            print("[PASS] Model SHA-256 in provenance")

            return

        except ValueError as error:
            errors.append(str(error))

    raise ValueError(
        "No matching verified provenance: "
        + "; ".join(errors)
    )


def pull_modelkit(config, wsl_distro=None):

    run_command(
        [
            "kit",
            "pull",
            image_reference(config)
        ],
        wsl_distro
    )

    print("[PASS] ModelKit pulled by digest")


def main():

    parser = argparse.ArgumentParser(
        description="Secure ModelKit verifier"
    )

    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG
    )

    parser.add_argument(
        "--wsl-distro",
        default=None
    )

    parser.add_argument(
        "--pull",
        action="store_true"
    )

    args = parser.parse_args()

    try:

        config = load_config(args.config)

        print("===== SECURE MODELKIT VERIFIER =====")
        print("Version:", config["version"])
        print("Artifact:", image_reference(config))

        verify_signature(
            config,
            args.wsl_distro
        )

        verify_provenance(
            config,
            args.wsl_distro
        )

        if args.pull:
            pull_modelkit(
                config,
                args.wsl_distro
            )

        print("MODELKIT VERIFICATION PASSED")

        return 0

    except (
        ValueError,
        RuntimeError,
        KeyError,
        TypeError,
        OSError,
        subprocess.TimeoutExpired
    ) as error:

        print("VERIFICATION FAILED:", error)
        print("MODEL USE DENIED")

        return 1


if __name__ == "__main__":
    sys.exit(main())
