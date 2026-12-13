# Secure Model Supply Chain
## Guide de démonstration

## 1. Objectif du projet

Ce projet met en place une chaîne de sécurisation d'un modèle CNN entraîné
sur Fashion-MNIST. L'objectif est de protéger le modèle depuis son packaging
jusqu'à sa distribution et sa vérification.

Les objectifs sont :
- analyser le modèle et ses dépendances ;
- générer un inventaire logiciel (SBOM) ;
- détecter les vulnérabilités connues ;
- signer le ModelKit avec Cosign ;
- générer et vérifier une attestation SLSA Provenance v1 ;
- vérifier l'artefact avant son téléchargement ;
- illustrer les risques de falsification et d'empoisonnement des données.

## 2. Architecture de sécurité

La chaîne repose sur les composants suivants :

1. **ModelScan** : analyse du fichier modèle.
2. **Syft** : génération d'un SBOM au format CycloneDX.
3. **Trivy** : analyse du SBOM.
4. **KitOps** : packaging du modèle dans un ModelKit OCI.
5. **Cosign** : signature keyless du digest du ModelKit.
6. **SLSA Provenance v1** : attestation des informations de construction.
7. **ModelKit Verifier** : vérification de la signature et de la provenance avant le téléchargement.
8. **Kyverno** : contrôle de signature d'une image de conteneur de test dans Kubernetes.

La vérification du ModelKit et la politique Kyverno concernent deux artefacts distincts.

## 3. Packaging et publication

Le fichier `Kitfile` définit le package :

- Nom : `fashion-mnist-secure-modelkit`
- Version : `1.1.0`
- Modèle : `FashionCNN`
- Fichier : `artifacts/fashion_cnn.pth`

Le workflow `.github/workflows/publish-modelkit.yml` :
1. installe KitOps ;
2. télécharge et vérifie le dataset à partir de son manifeste ;
3. construit et publie le ModelKit sur GHCR ;
4. récupère le digest de l'artefact ;
5. signe le digest avec Cosign ;
6. vérifie la signature ;
7. génère la provenance SLSA ;
8. atteste et vérifie cette provenance.

Digest utilisé dans les tests :

`sha256:2bdaaa3520b9538d76b94591629f17af9c90861678e3409d6333973b50837c85`

## 4. Vérification du ModelKit

Le vérificateur se trouve dans :

`security/modelkit_verifier/verify_modelkit.py`

Il vérifie notamment :
- la signature Cosign ;
- l'identité du workflow GitHub Actions ;
- l'émetteur OIDC ;
- l'attestation SLSA ;
- le digest du ModelKit ;
- le dépôt, le workflow, la référence Git et le commit attendus ;
- la version du ModelKit et celle de KitOps.

### Vérification sans téléchargement

Depuis la racine du projet :

```powershell
python .\security\modelkit_verifier\verify_modelkit.py
```

Cette commande vérifie la signature et la provenance du ModelKit sans le télécharger.

### Vérification avec téléchargement

```powershell
python .\security\modelkit_verifier\verify_modelkit.py --pull
```

Le téléchargement n'est effectué que si les vérifications de sécurité réussissent.

### Tests réalisés

| Test | Résultat |
|---|---|
| Vérification de la signature et de la provenance | Réussi |
| Vérification suivie du téléchargement | Réussi |
| Digest incorrect | Rejeté avant téléchargement |

Les preuves sont conservées dans `security/modelkit_verifier/test_results/` :
- `verification_success.txt`
- `pull_success.txt`
- `negative_test.txt`
- `test_summary.md`

## 5. Analyse de sécurité du modèle

### ModelScan

Le rapport `reports/modelscan_report.json` indique :
- 1 fichier de modèle analysé ;
- 0 problème détecté ;
- 0 erreur de scan.

Version utilisée : ModelScan 0.8.8.

### SBOM avec Syft

Syft génère un inventaire des composants logiciels au format CycloneDX.

Fichiers :
- `reports/sbom.cdx.json`
- `reports/sbom-trivy.cdx.json`

Chaque SBOM contient 33 composants.

### Analyse avec Trivy

Le rapport `reports/trivy_report.json` indique :
- 0 vulnérabilité ;
- 0 mauvaise configuration ;
- 0 secret détecté ;
- 0 problème de licence signalé.

Ces résultats correspondent aux analyses effectuées le 9 décembre 2026. Ils ne constituent pas une garantie permanente de sécurité.

## 6. Expérience de tampering

L'expérience consiste à modifier artificiellement le fichier de poids du modèle.

Fichiers concernés :
- `experiments/tampering/fashion_cnn_original_copy.pth`
- `experiments/tampering/fashion_cnn_tampered.pth`
- `experiments/tampering/Kitfile.tampered.yaml`

Les empreintes SHA-256 montrent que :
- le modèle original et sa copie possèdent la même empreinte ;
- le fichier modifié possède une empreinte différente.

Cette expérience démontre une modification du fichier. Elle ne démontre pas, à elle seule, une baisse de précision du modèle.

## 7. Expérience de data poisoning

L'expérience utilise une attaque par *label flipping* : une partie des étiquettes des données d'entraînement est volontairement modifiée.

Paramètres :
- taux d'empoisonnement : 20 % ;
- étiquettes modifiées : 10 800 sur 54 000 exemples d'entraînement ;
- données de test : 10 000 exemples.

Résultats :

| Mesure | Modèle original | Modèle empoisonné |
|---|---:|---:|
| Accuracy | 91,38 % | 90,76 % |
| Loss | 0,2372 | 0,4672 |

La précision diminue de 0,62 point de pourcentage. L'effet varie selon les classes.

Les résultats sont disponibles dans :
- `experiments/data_poisoning/model_comparison.json`
- `experiments/data_poisoning/poisoning_metadata.json`
- `reports/final_evaluation.json`

## 8. Contrôle d'admission avec Kyverno

Le projet inclut une politique Kyverno pour vérifier la signature Cosign d'une image de conteneur avant son admission dans Kubernetes.

Fichiers :
- `kyverno-image-policy.yaml`
- `kyverno-test-pod.yaml`
- `Dockerfile.kyverno-test`
- `.github/workflows/sign-kyverno-test.yml`

**Limite importante :** cette politique cible uniquement l'image de test `ghcr.io/salmagarboune/kyverno-test:*`. Elle ne contrôle pas directement le ModelKit. La vérification du ModelKit est assurée par le script dédié.

Les tests d'admission ont été réalisés sur le cluster Kubernetes :

- Test positif : l'image signée `1.0.0` est acceptée.
- Test négatif : l'image non signée `1.0.1` est rejetée par Kyverno.

Les sorties des tests sont conservées dans :

- `reports/kyverno/positive-test.txt`
- `reports/kyverno/negative-test.txt`

## 9. Limites et périmètre de sécurité

- Le vérificateur protège les téléchargements effectués à travers lui. Un accès direct au registre peut contourner cette vérification.
- Une signature valide prouve l'intégrité de l'artefact signé et l'identité du signataire vérifié ; elle ne garantit pas la qualité du modèle.
- La vérification d'une attestation SLSA Provenance v1 ne signifie pas que le projet atteint le niveau SLSA Build Level 2 ou 3.
- Le vérificateur contient un digest et un commit attendus. Ils doivent être actualisés et les tests répétés lors d'une nouvelle publication.

## 10. Ordre conseillé pour la démonstration

1. Présenter le modèle Fashion-MNIST et le fichier `Kitfile`.
2. Montrer les résultats ModelScan, Syft et Trivy.
3. Présenter le workflow GitHub Actions de publication.
4. Exécuter le vérificateur en mode sans téléchargement.
5. Exécuter le vérificateur avec `--pull`.
6. Présenter le test négatif avec un digest incorrect.
7. Montrer l'expérience de tampering.
8. Présenter les résultats du data poisoning.
9. Expliquer le contrôle d'admission Kyverno et son périmètre.
10. Terminer par les limites et les perspectives d'amélioration.

## 11. Principales preuves du projet

- Rapports d'analyse : `reports/`
- Expérience de tampering : `experiments/tampering/`
- Expérience de data poisoning : `experiments/data_poisoning/`
- Vérificateur : `security/modelkit_verifier/`
- Preuves des tests du vérificateur : `security/modelkit_verifier/test_results/`
- Workflows CI/CD : `.github/workflows/`