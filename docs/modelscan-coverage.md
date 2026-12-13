# ModelScan Coverage and Serialization Security

## Scanner configuration

- Tool: ModelScan
- Version: 0.8.8
- Execution environment: Docker
- Model architecture: FashionCNN
- Dataset: Fashion-MNIST

## Experimental results

| Artifact | Scanned components | Detected issues | Exit code |
|---|---:|---:|---:|
| Original PyTorch checkpoint (.pth) | 1 | 0 | 0 |
| Safetensors checkpoint | 0 | 0 | 3 |

## Interpretation

ModelScan successfully inspected the pickle component of the original PyTorch checkpoint and reported no detected security issues.

The Safetensors artifact was skipped by the current scanner configuration. Therefore, its zero-issue report cannot be interpreted as a successful security scan.

## Alternative security controls

The production model uses Safetensors to avoid arbitrary Python object deserialization through the model weights format.

Additional controls include:

- Mandatory serialization format validation.
- Maximum artifact size validation.
- Tensor name, shape and data type validation.
- NaN and infinity detection.
- Model architecture compatibility checks.
- Model quality validation.
- SHA-256 integrity verification.
- Planned release signature and provenance enforcement.

## Residual risks

Safetensors does not prevent data poisoning, malicious model behavior, compromised inference code or dependency vulnerabilities.

Cryptographic verification, trusted build processes, vulnerability scanning and model evaluation remain necessary.