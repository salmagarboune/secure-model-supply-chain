# Supply chain threat model — report starter

## Scope and trust boundary

CPU-only Fashion-MNIST CNN, training outputs, source code, GitHub Actions, GHCR, kind Kubernetes, Kyverno, KServe. Main branch/authorized workflow and deployment operators are trusted; registry contents and inference requests are untrusted. Registry credentials are read-only in cluster and kept out of source. This is a local academic demo, not a hardened multi-tenant production environment.

| Threat | Control | Actual evidence to include | Residual risk |
|---|---|---|---|
| Executable code in pickle checkpoint | ModelScan on legacy formats; approved Safetensors-only inference, no pickle load | ModelScan before/after reports; serialization validation | ModelScan does not scan Safetensors content for semantic behavior; parser flaws and malicious numerical weights remain possible |
| Model swapped after training | OCI SHA-256 digest; keyless Cosign with exact authorized workflow identity | Verification report and digest | Compromised signer/workflow could publish malicious content |
| Unauthorized build provenance | Signed SLSA-format provenance; expected source commit and model SHA checked | Real verifier output, 11 unit tests | Attestation does not establish a formal SLSA level or independently prove the historical training process |
| Vulnerable inference environment | Syft CycloneDX SBOM, direct Trivy image scan, release gate before signing | Final scanned image report and CI result | Unfixed HIGH CVEs only if individually reviewed and time-bounded; scanner blind spots |
| Mutable/unsigned deployment | Kyverno Deny, Fail, digest policy, workflow identities, custom ModelKit extractor | Signed positive and real unsigned negative server dry-runs | Policy implementation/administrator compromise; network failure must fail closed |
| Post-pull model tampering | Verify before pulling, compare unpacked SHA-256, read-only model volume, predictor independently checks hash | Actual init and predictor logs; modified-weights test | Runtime compromise can invalidate assumptions |
| Poisoned training labels | Dataset version/hash validation, trusted data pipeline, independent held-out accuracy and class metrics | Salma's actual clean/poisoned metrics and confusion matrices | A small targeted change may pass aggregate accuracy thresholds; signing and serialization cannot detect semantic poisoning |
| Credential exposure | Short-lived Actions OIDC for signing, limited read:packages credentials for cluster | Policy/config (NOT the token) | Kubernetes secret access must be restricted |
| Abusive inference input | Shape, batch size, finite numeric values and pixel range checks; resource caps | API tests | Network/application rate limiting and adversarial robustness remain outside core scope |

## Results already demonstrated

- Safetensors migration: 91.38% accuracy on 10,000 test images, 100% prediction agreement, maximum logit difference 0.
- Local serving consistency: 100/100 predictions matched, 94% accuracy on the small test subset; this is not the full dataset test accuracy.
- ModelKit v1.2.0 verified digest: sha256:80ffcddf03876a1369ec93520536cc1df54fc3f01f0fd6ce501be3749a5878e1.
- Verified weights SHA-256: ca8676023a08ca1e1760809732945f6291cadbef5c12b463398b5b54fa322182.
- Earlier runtime scan (not final serving image): 196 findings, 0 CRITICAL, 0 fixable HIGH, 47 unfixed HIGH. Record actual final image results separately.
- Kyverno admitted the genuine signed ModelKit and refused an incorrect expected signing identity (server-side dry runs). The policy denied the request because the certificate SAN did not match. See reports/deployment/kyverno-modelkit-positive.txt and kyverno-unauthorized-signer.txt.
- Salma's 20% label-flip experiment: 91.38% clean versus 90.76% poisoned test accuracy (−0.62 percentage points), loss 0.237216 versus 0.467194. Compare class-level metrics in experiments/data_poisoning.
- The controlled real unsigned-artifact test and the full KServe deployment are pending CI and runtime approval. Insert measured results only. See [final checklist](final-demo-and-status.md) and [runtime risk review](runtime-risk-review.md).

## Report structure

1. Problem and objectives
2. Baseline and experimental method (dataset, test split, model)
3. Pipeline architecture and threat model
4. Implementation: safe serialization, artifact packaging, scanning, signature and provenance
5. Deployment and admission-control experiments
6. Tampered model and data-poisoning experiments
7. Results, residual risk and limitations
8. Conclusion and reproducibility instructions
