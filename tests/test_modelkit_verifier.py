
import base64
import copy
import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(ROOT / "security/modelkit_verifier")
)

import verify_modelkit as verifier


@pytest.fixture
def config():

    path = (
        ROOT
        / "security/modelkit_verifier"
        / "release-config.json"
    )

    data = json.loads(
        path.read_text(encoding="utf-8-sig")
    )

    # Synthetic test values only.
    # These are NOT real published release identifiers.
    data["digest"] = "sha256:" + "a" * 64
    data["expected_commit"] = "b" * 40

    return data


@pytest.fixture
def statement(config):

    return {
        "predicateType": config["expected_predicate"],
        "subject": [
            {
                "name": config["image"],
                "digest": {
                    "sha256": config["digest"][7:]
                }
            }
        ],
        "predicate": {
            "buildDefinition": {
                "externalParameters": {
                    "repository": (
                        config["expected_repository"]
                    ),
                    "ref": "refs/heads/main",
                    "workflow": (
                        config["expected_workflow"]
                    ),
                    "modelkitTag": "1.2.0"
                },
                "internalParameters": {
                    "kitopsVersion": (
                        config["expected_kitops_version"]
                    )
                },
                "resolvedDependencies": [
                    {
                        "uri": (
                            "git+https://github.com/"
                            + config["expected_repository"]
                            + ".git@"
                            + config["expected_commit"]
                        ),
                        "digest": {
                            "gitCommit": (
                                config["expected_commit"]
                            )
                        }
                    },
                    {
                        "uri": (
                            "urn:modelkit:release-input:"
                            "artifacts/fashion_cnn.safetensors"
                        ),
                        "digest": {
                            "sha256": (
                                config["expected_model_sha256"]
                            )
                        }
                    }
                ]
            }
        }
    }


def test_valid_v120_provenance(config, statement):

    assert verifier.validate_provenance(
        statement, config
    )


def test_wrong_modelkit_version(config, statement):

    modified = copy.deepcopy(statement)

    modified["predicate"]["buildDefinition"][
        "externalParameters"
    ]["modelkitTag"] = "1.1.0"

    with pytest.raises(
        ValueError,
        match="modelkitTag"
    ):
        verifier.validate_provenance(
            modified, config
        )


def test_tampered_digest(config, statement):

    statement["subject"][0]["digest"][
        "sha256"
    ] = "c" * 64

    with pytest.raises(
        ValueError,
        match="subject mismatch"
    ):
        verifier.validate_provenance(
            statement, config
        )


def test_wrong_git_commit(config, statement):

    statement["predicate"]["buildDefinition"][
        "resolvedDependencies"
    ][0]["digest"]["gitCommit"] = "c" * 40

    with pytest.raises(
        ValueError,
        match="Git commit mismatch"
    ):
        verifier.validate_provenance(
            statement, config
        )


def test_wrong_model_hash(config, statement):

    statement["predicate"]["buildDefinition"][
        "resolvedDependencies"
    ][1]["digest"]["sha256"] = "d" * 64

    with pytest.raises(
        ValueError,
        match="Model SHA-256 mismatch"
    ):
        verifier.validate_provenance(
            statement, config
        )


def test_wrong_repository(config, statement):

    statement["predicate"]["buildDefinition"][
        "externalParameters"
    ]["repository"] = "untrusted/repository"

    with pytest.raises(
        ValueError,
        match="repository"
    ):
        verifier.validate_provenance(
            statement, config
        )


def test_wrong_workflow(config, statement):

    statement["predicate"]["buildDefinition"][
        "externalParameters"
    ]["workflow"] = "untrusted-workflow"

    with pytest.raises(
        ValueError,
        match="workflow"
    ):
        verifier.validate_provenance(
            statement, config
        )


def test_missing_digest(config, tmp_path):

    config["digest"] = None

    path = tmp_path / "release.json"

    path.write_text(json.dumps(config))

    with pytest.raises(
        ValueError,
        match="digest"
    ):
        verifier.load_config(path)


def test_attestation_decoding(statement):

    envelope = {
        "payload": base64.b64encode(
            json.dumps(statement).encode()
        ).decode()
    }

    decoded = verifier.extract_attestations(
        json.dumps(envelope)
    )

    assert decoded == [statement]


def test_signature_uses_trusted_identity(config):

    with patch.object(
        verifier, "run_command"
    ) as command:

        verifier.verify_signature(config)

        arguments = command.call_args.args[0]

        assert verifier.image_reference(
            config
        ) in arguments

        assert (
            "--certificate-identity="
            + config["expected_identity"]
        ) in arguments

        assert (
            "--certificate-oidc-issuer="
            + config["expected_issuer"]
        ) in arguments


def test_failed_signature_prevents_pull(
    config, tmp_path
):

    path = tmp_path / "release.json"

    path.write_text(json.dumps(config))

    with (
        patch.object(
            sys,
            "argv",
            [
                "verify_modelkit.py",
                "--config",
                str(path),
                "--pull"
            ]
        ),
        patch.object(
            verifier,
            "verify_signature",
            side_effect=RuntimeError(
                "Invalid signature"
            )
        ),
        patch.object(
            verifier,
            "verify_provenance"
        ) as provenance,
        patch.object(
            verifier,
            "pull_modelkit"
        ) as pull
    ):

        assert verifier.main() == 1

        provenance.assert_not_called()
        pull.assert_not_called()
