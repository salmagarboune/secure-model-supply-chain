# ModelKit Verifier — Test Evidence

Date: 2026-12-12

## 1. Verification without download

- Script: `verify_modelkit.py`
- Result: PASS
- Cosign signature: valid
- SLSA provenance: verified
- Repository, workflow, commit and artifact digest: matched
- ModelKit download: not performed

Evidence: `verification_success.txt`

## 2. Verification followed by ModelKit download

- Command: `python verify_modelkit.py --pull`
- Result: PASS
- Signature verification: passed
- Provenance verification: passed
- KitOps pull: successful
- Retrieved digest:
  `sha256:2bdaaa3520b9538d76b94591629f17af9c90861678e3409d6333973b50837c85`

Evidence: `pull_success.txt`

## 3. Negative test — incorrect digest

- Test method: temporary copy of the verifier
- Expected digest: deliberately replaced with an all-zero digest
- Cosign result: `no signatures found`
- Verifier result: security failure; artifact use prohibited
- Provenance verification: not reached
- ModelKit download: not performed
- Result: PASS — invalid artifact rejected before download

Evidence: `negative_test.txt`

## Security scope and limitations

The verifier checks the ModelKit signature and provenance before executing the KitOps pull operation, when retrieval is performed through this verifier.

This does not prevent users or other processes from bypassing the verifier and accessing the registry directly.

The signed SLSA Provenance v1 attestation is verified, but this alone does not establish SLSA Build Level 2 or Level 3.
