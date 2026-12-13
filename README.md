# Secure Model Supply Chain with OCI ModelKits

**Sécurisation du cycle de vie et de la distribution des modèles de Machine Learning**

## Présentation

Ce projet consiste à concevoir et mettre en œuvre une chaîne sécurisée de gestion et de distribution de modèles de Machine Learning, en s'appuyant sur le format **OCI ModelKit**.

L'objectif est de protéger les modèles contre les modifications non autorisées, de contrôler leur provenance, d'analyser leurs composants et de vérifier leur authenticité avant leur utilisation.

Le projet utilise plusieurs outils complémentaires : KitOps, Cosign, SLSA, ModelScan, Syft, Trivy et Kyverno.

## Objectifs

- Conditionner un modèle ML dans un package OCI ModelKit.
- Vérifier l'intégrité et la provenance des artefacts.
- Signer les packages avec Cosign en mode keyless.
- Générer et vérifier une attestation SLSA de provenance.
- Analyser les modèles avec ModelScan.
- Générer des SBOM avec Syft.
- Scanner les vulnérabilités avec Trivy.
- Détecter les modifications non autorisées.
- Étudier l'impact d'une attaque par empoisonnement des données.
- Appliquer une politique d'admission Kubernetes avec Kyverno.

## Architecture de la solution

La chaîne de sécurisation repose sur les étapes suivantes :

1. **Préparation du modèle** : entraînement et évaluation d'un modèle CNN sur Fashion-MNIST.
2. **Packaging** : création d'un ModelKit OCI avec KitOps.
3. **Vérification des données** : contrôle du hash SHA-256 du dataset à partir d'un manifeste.
4. **Publication** : envoi du package vers GitHub Container Registry (GHCR).
5. **Signature** : signature cryptographique keyless avec Cosign.
6. **Provenance** : génération et attestation des informations de provenance au format SLSA.
7. **Analyse de sécurité** : inspection du modèle, génération des SBOM et scan des vulnérabilités.
8. **Vérification** : contrôle de la signature, du digest, de l'identité du workflow et de l'attestation avant le téléchargement du modèle.
9. **Admission Kubernetes** : vérification des images signées avec une politique Kyverno dédiée.

## Technologies utilisées

| Technologie | Rôle |
|---|---|
| Python / PyTorch | Développement et entraînement du modèle |
| Fashion-MNIST | Dataset expérimental |
| KitOps | Packaging au format OCI ModelKit |
| GitHub Actions | Automatisation du pipeline CI/CD |
| GitHub Container Registry | Stockage et distribution des artefacts |
| Cosign | Signature et vérification cryptographique |
| SLSA | Attestation de provenance |
| ModelScan | Analyse de sécurité des modèles ML |
| Syft | Génération des SBOM |
| Trivy | Scan des vulnérabilités et configurations |
| Kubernetes / k3d | Environnement de test |
| Kyverno | Politique de contrôle des images à l'admission |

## Structure du projet

```text
secure-model-supply-chain/
│
├── .github/
│   └── workflows/
│       ├── publish-modelkit.yml
│       └── sign-kyverno-test.yml
│
├── artifacts/
│   └── fashion_cnn.pth
│
├── config/
│   └── model_config.json
│
├── data/
│   └── raw/                  # Données brutes non versionnées
│
├── experiments/
│   ├── data_poisoning/
│   └── tampering/
│
├── provenance/
│   ├── dataset_manifest.json
│   └── generate_slsa_predicate.py
│
├── reports/
│   ├── modelscan_report.json
│   ├── sbom.cdx.json
│   ├── sbom-trivy.cdx.json
│   ├── trivy_report.json
│   └── kyverno/
│
├── security/
│   └── modelkit_verifier/
│       ├── verify_modelkit.py
│       └── test_results/
│
├── src/
│   ├── data_loader.py
│   ├── download_dataset.py
│   ├── evaluate_final.py
│   ├── explore_dataset.py
│   ├── model.py
│   ├── test_model.py
│   ├── train.py
│   └── verify_model.py
│
├── Kitfile
├── kyverno-image-policy.yaml
├── kyverno-test-pod.yaml
├── kyverno-values.yaml
├── Dockerfile.kyverno-test
├── requirements.txt
├── requirements-secure.txt
└── DEMO_GUIDE.md
```

## Résultats expérimentaux

### 1. Modèle de référence

Le modèle CNN entraîné sur Fashion-MNIST atteint une accuracy de **91,38 %**.

### 2. Analyse de sécurité

- **ModelScan** : 1 modèle analysé, aucune anomalie détectée.
- **Syft** : génération de deux SBOM au format CycloneDX, contenant chacun 33 composants.
- **Trivy** : aucun problème détecté dans le rapport généré : vulnérabilités, mauvaises configurations, secrets ou problèmes de licence.

Ces résultats correspondent aux analyses effectuées à la date des tests et ne constituent pas une garantie permanente d'absence de vulnérabilités.

### 3. Vérification cryptographique

Le vérificateur personnalisé contrôle notamment :

- La signature Cosign.
- L'identité du workflow GitHub Actions.
- L'émetteur OIDC.
- Le digest du package.
- L'attestation de provenance SLSA.

Des tests positifs et négatifs ont été réalisés, notamment un test de rejet d'un digest incorrect.

### 4. Expérience de tampering

Une copie du modèle original a été comparée à une version modifiée.

Les empreintes SHA-256 montrent que la modification du fichier entraîne un changement de son empreinte, permettant de mettre en évidence une altération de l'artefact.

### 5. Expérience de data poisoning

Une expérience d'empoisonnement par modification des labels a été réalisée avec un taux de 20 % sur les données d'entraînement.

| Indicateur | Modèle original | Modèle empoisonné |
|---|---:|---:|
| Accuracy | 91,38 % | 90,76 % |
| Loss | 0,2372 | 0,4672 |

L'expérience montre une baisse de 0,62 point de pourcentage de l'accuracy et une augmentation de la loss.

### 6. Tests d'admission Kyverno

Une politique Kyverno a été déployée sur un cluster Kubernetes de test.

- **Test positif** : l'image signée `1.0.0` est acceptée.
- **Test négatif** : l'image non signée `1.0.1` est rejetée.

Les sorties de ces tests sont conservées dans `reports/kyverno/`.

**Périmètre important :** la politique Kyverno présentée dans ce projet cible l'image de test `kyverno-test`. La vérification du ModelKit principal est assurée séparément par le vérificateur personnalisé.

## Installation et environnement

Le projet a été développé et testé sous Windows avec Python, Docker et un environnement Kubernetes k3d.

Pour préparer l'environnement Python :

```powershell
python -m venv .venv

.\.venv\Scripts\Activate.ps1

python -m pip install -r requirements.txt
```

Les dépendances supplémentaires liées aux outils de sécurisation sont documentées dans `requirements-secure.txt`.

Les outils externes comme Docker, KitOps, Cosign, Syft, Trivy, ModelScan, kubectl et Kyverno doivent être installés et configurés selon les besoins de chaque étape.

## Documentation et démonstration

Le fichier **[DEMO_GUIDE.md](DEMO_GUIDE.md)** contient le déroulement détaillé de la démonstration, les commandes utilisées, les vérifications réalisées et les principales limites de la solution.

Les rapports et preuves expérimentales sont disponibles dans les dossiers `reports/`, `experiments/` et `security/modelkit_verifier/test_results/`.

## Limites et considérations de sécurité

- Une signature valide garantit l'intégrité de l'artefact et l'identité du signataire selon les règles configurées, mais ne garantit pas la qualité ou la performance du modèle.
- La vérification personnalisée protège les téléchargements qui passent effectivement par ce mécanisme. Un accès direct au registre peut contourner cette vérification.
- La vérification d'une attestation de provenance ne signifie pas automatiquement que le projet atteint un niveau de conformité SLSA Build Level 2 ou 3.
- La politique Kyverno est limitée au périmètre de test décrit précédemment.
- Les résultats des scanners dépendent des versions des outils, des bases de vulnérabilités et de la date d'analyse.

## Auteurs

**GARBOUNE Salma**  
**MEKKANI Wijdane**  

Master Intelligence Artificielle  
Faculté des Sciences Semlalia de Marrakech (FSSM)  
Université Cadi Ayyad

---

*Projet académique — Sécurisation de la chaîne d'approvisionnement des modèles de Machine Learning.*
