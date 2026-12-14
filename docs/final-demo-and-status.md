# v1.2.0 demonstration and completion checklist

## Evidence available

- The model-only release was reviewed and merged in PR #2. ModelKit v1.2.0 is published as `ghcr.io/salmagarboune/fashion-mnist-secure-modelkit@sha256:80ffcddf03876a1369ec93520536cc1df54fc3f01f0fd6ce501be3749a5878e1`. The approved source commit is `180ce96bc0ca6e30d91ca989edd873089cc2f723`.
- Baseline test accuracy: 91.38% on 10,000 images. Safetensors conversion preserved all 10,000 predictions and logits. Local inference API matched 100/100 predictions; 94% was the subset accuracy, not a new full-dataset result.
- The custom verifier passed real keyless signature, SLSA-format provenance, commit and model SHA-256 checks, then pulled the OCI digest. The extracted weights matched `ca8676023a08ca1e1760809732945f6291cadbef5c12b463398b5b54fa322182`.
- Kyverno accepted a signed ModelKit reference on server-side dry run and rejected a deliberately incorrect expected signer with an explicit certificate identity mismatch. The positive test passed again after removing the negative test policy. See `reports/deployment/kyverno-modelkit-positive.txt` and `kyverno-unauthorized-signer.txt`. These are admission tests, not a running inference service.
- Salma's label-flip poisoning experiment changed 20% of the training labels (10,800 of 54,000). Clean accuracy 91.38%, poisoned accuracy 90.76%, a decrease of 0.62 percentage points; loss 0.237216 to 0.467194. This shows that aggregate accuracy alone can miss serious class-level degradation. See actual comparison and matrices under `experiments/data_poisoning/`.
- Base runtime CI correctly denied 47 unfixed HIGH findings across 11 distinct CVEs. See [review](runtime-risk-review.md). No exceptions are approved.

## Final tests to collect

1. In PR #1, inspect the green model-security checks and the runtime and final-serving build/scan artifacts. A denied vulnerability policy must stay red until remediation or reviewed, narrow exceptions satisfy it.
2. Run the isolated unsigned-ModelKit admission experiment. A successful negative test means a real pushed unsigned artifact was refused for a signature failure, not because the digest does not exist or a registry is unreachable.
3. After review and merge, run **Final serving image release** from main in Actions. Only a successful gate allows the image to be published and signed. Download the `signed-serving-reference` artifact.
4. In PowerShell at the project root, confirm `kubectl config current-context` is `kind-secure-ml` and that KServe, cert-manager and Kyverno are Ready. Create registry pull secrets through `python deployment/final/create_ghcr_secrets.py` if needed (do not commit credentials).
5. Render the actual signed serving digest: `python deployment/final/render.py --serving-ref "REAL_SIGNED_REFERENCE_FROM_CI"`. Do not use the placeholder literally. Review the generated policies and InferenceService. Apply 01, 02 and 03 and verify policy readiness; use server-side dry run for positive and negative admission tests. The production policy pins the exact reviewed serving and model digest. A rejected replacement digest is an allowlist test, not by itself proof of signature rejection.
6. Only after successful admission and risk approval, apply `04-inferenceservice.json`, wait for the InferenceService and its actual predictor Pod, confirm initializer logs contain VERIFIED MODEL READY, then port-forward the predictor service and run `python deployment/test_inference.py` and `python deployment/test_serving_consistency.py`. Save actual logs and results. A Ready pod, real verified ModelKit retrieval and successful inference are necessary for the deployment acceptance criterion.

## Report boundary

The demonstrated artifact lifecycle is complete. Full signed runtime/KServe deployment is still pending. Do not claim a formal SLSA level, a vulnerability-free image, successful execution of a malicious pickle, or end-to-end deployment without evidence. Use the [threat model](final-threat-model.md) and the original evidence to write the report; distinguish facts, experiments, and residual risks.
