
# Étape 8 — Vérification cryptographique et récupération sécurisée du ModelKit

from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
from typing import Any


# --------------------------------------------------
# 1. Configuration du ModelKit autorisé
# --------------------------------------------------

IMAGE = (
    "ghcr.io/salmagarboune/"
    "fashion-mnist-secure-modelkit"
)

DIGEST = (
    "sha256:"
    "2bdaaa3520b9538d76b94591629f17af"
    "9c90861678e3409d6333973b50837c85"
)

IMAGE_REF = f"{IMAGE}@{DIGEST}"

EXPECTED_IDENTITY = (
    "https://github.com/salmagarboune/"
    "secure-model-supply-chain/"
    ".github/workflows/publish-modelkit.yml"
    "@refs/heads/main"
)

EXPECTED_ISSUER = (
    "https://token.actions.githubusercontent.com"
)

EXPECTED_REPOSITORY = (
    "salmagarboune/secure-model-supply-chain"
)

EXPECTED_WORKFLOW = (
    "salmagarboune/secure-model-supply-chain/"
    ".github/workflows/publish-modelkit.yml"
    "@refs/heads/main"
)

EXPECTED_PREDICATE = (
    "https://slsa.dev/provenance/v1"
)

EXPECTED_COMMIT = (
    "c3560c78226c0813fbebc392b2fd83092137e2b6"
)


# --------------------------------------------------
# 2. Exécution des commandes dans Kali WSL
# --------------------------------------------------

def run_wsl(command: list[str]) -> subprocess.CompletedProcess:
    full_command = [
        "wsl",
        "-d",
        "kali-linux",
        "--",
        *command
    ]

    print("\nCommande :", " ".join(full_command))

    result = subprocess.run(
        full_command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180
    )

    if result.stdout:
        print(result.stdout)

    if result.stderr:
        print(result.stderr)

    if result.returncode != 0:
        raise RuntimeError(
            f"Échec de la commande (code {result.returncode})."
        )

    return result


# --------------------------------------------------
# 3. Vérification de la signature Cosign
# --------------------------------------------------

def verify_signature() -> None:

    print("\n[1/3] Vérification de la signature Cosign...")

    run_wsl([
        "/usr/bin/cosign",
        "verify",
        IMAGE_REF,
        f"--certificate-identity={EXPECTED_IDENTITY}",
        f"--certificate-oidc-issuer={EXPECTED_ISSUER}"
    ])

    print("SUCCÈS : signature Cosign valide.")


# --------------------------------------------------
# 4. Récupération du contenu de l'attestation
# --------------------------------------------------

def extract_attestation(output: str) -> dict[str, Any]:

    decoder = json.JSONDecoder()

    # La sortie Cosign peut contenir du texte avant le JSON.
    position = output.find('{"payload"')

    if position == -1:
        raise ValueError(
            "Impossible de trouver le JSON de l'attestation."
        )

    envelope, _ = decoder.raw_decode(output[position:])

    payload = base64.b64decode(
        envelope["payload"],
        validate=True
    )

    return json.loads(payload.decode("utf-8"))


# --------------------------------------------------
# 5. Vérification de l'attestation SLSA
# --------------------------------------------------

def verify_provenance() -> None:

    print("\n[2/3] Vérification de l'attestation SLSA...")

    result = run_wsl([
        "/usr/bin/cosign",
        "verify-attestation",
        "--type",
        "slsaprovenance1",
        IMAGE_REF,
        f"--certificate-identity={EXPECTED_IDENTITY}",
        f"--certificate-oidc-issuer={EXPECTED_ISSUER}",
        "-o",
        "json"
    ])

    statement = extract_attestation(result.stdout)

    # Vérifier le type de provenance.
    if statement.get("predicateType") != EXPECTED_PREDICATE:
        raise ValueError("Type de provenance inattendu.")

    # Vérifier le sujet et le digest exact.
    subjects = statement.get("subject", [])

    matching_subject = any(
        subject.get("name") == IMAGE
        and subject.get("digest", {}).get("sha256")
        == DIGEST.removeprefix("sha256:")
        for subject in subjects
    )

    if not matching_subject:
        raise ValueError(
            "Le digest de l'attestation ne correspond pas au ModelKit."
        )

    predicate = statement.get("predicate", {})
    build = predicate.get("buildDefinition", {})

    external = build.get("externalParameters", {})
    internal = build.get("internalParameters", {})

    # Vérifier les métadonnées de publication.
    checks = {
        "repository": (
            external.get("repository"),
            EXPECTED_REPOSITORY
        ),
        "ref": (
            external.get("ref"),
            "refs/heads/main"
        ),
        "workflow": (
            external.get("workflow"),
            EXPECTED_WORKFLOW
        ),
        "modelkitTag": (
            external.get("modelkitTag"),
            "1.1.0"
        ),
        "kitopsVersion": (
            internal.get("kitopsVersion"),
            "1.17.0"
        )
    }

    for name, (actual, expected) in checks.items():

        if actual != expected:
            raise ValueError(
                f"Métadonnée incorrecte : {name}. "
                f"Attendu : {expected}, obtenu : {actual}"
            )

    # Vérifier le commit Git déclaré.
    dependencies = build.get("resolvedDependencies", [])

    commit_found = any(
        dependency.get("digest", {}).get("gitCommit")
        == EXPECTED_COMMIT
        for dependency in dependencies
    )

    if not commit_found:
        raise ValueError(
            "Le commit Git attendu est absent de la provenance."
        )

    print("SUCCÈS : attestation SLSA vérifiée.")
    print("SUCCÈS : digest, dépôt, workflow et commit conformes.")


# --------------------------------------------------
# 6. Récupération du ModelKit après validation
# --------------------------------------------------

def pull_modelkit() -> None:

    print("\n[3/3] Récupération du ModelKit vérifié...")

    run_wsl([
        "kit",
        "pull",
        IMAGE_REF
    ])

    print("SUCCÈS : ModelKit récupéré par digest.")


# --------------------------------------------------
# 7. Programme principal
# --------------------------------------------------

def main() -> int:

    parser = argparse.ArgumentParser(
        description=(
            "Vérification sécurisée du ModelKit Fashion-MNIST."
        )
    )

    parser.add_argument(
        "--pull",
        action="store_true",
        help="Récupérer le ModelKit après vérification."
    )

    args = parser.parse_args()

    print("=" * 60)
    print("SECURE MODELKIT VERIFIER")
    print("=" * 60)

    print("Artefact :", IMAGE_REF)

    try:

        verify_signature()

        verify_provenance()

        print("\nToutes les vérifications sont réussies.")

        if args.pull:
            pull_modelkit()
        else:
            print(
                "\nMode vérification seule : "
                "aucun téléchargement effectué."
            )

        return 0

    except (
        RuntimeError,
        ValueError,
        KeyError,
        OSError,
        subprocess.TimeoutExpired,
        json.JSONDecodeError
    ) as error:

        print("\nÉCHEC DE SÉCURITÉ :", error)
        print("UTILISATION DU MODELE INTERDITE.")

        return 1


if __name__ == "__main__":
    sys.exit(main())
