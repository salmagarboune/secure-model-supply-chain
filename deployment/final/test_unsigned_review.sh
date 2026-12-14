#!/usr/bin/env bash
# Intended only for a fresh CI kind cluster. No GHCR changes, no signing.
set -euo pipefail
if [[ "$(kubectl config current-context)" != kind-modelkit-review-ci ]]; then
    echo "Refusing to run outside the disposable review cluster" >&2
    exit 1
fi
out="$PWD/reports/admission-ci"
mkdir -p "$out"
scratch="$(mktemp -d)"
pf=""
cleanup() {
    if [[ -n "$pf" ]]; then kill "$pf" 2>/dev/null || true; fi
    rm -rf "$scratch"
}
trap cleanup EXIT
kubectl create namespace registry-test
kubectl create namespace secure-ml-review
kubectl -n registry-test create deployment registry --image=registry:3
kubectl -n registry-test expose deployment registry --port=5000
kubectl -n registry-test rollout status deployment/registry --timeout=120s
kubectl -n registry-test port-forward svc/registry 5001:5000 > "$out/port-forward.log" 2>&1 &
pf=$!
for i in $(seq 1 30); do
    if curl -fsS http://127.0.0.1:5001/v2/ >/dev/null; then break; fi
    sleep 1
done
curl -fsS http://127.0.0.1:5001/v2/ >/dev/null
curl -fsSL --retry 3 https://github.com/kitops-ml/kitops/releases/download/v1.17.0/kitops-linux-x86_64.tar.gz -o "$scratch/kit.tar.gz"
echo "43e739d5a101db9994a6c539c41aacbdde9d368794c75f0623b5b4eaff12c3e2  $scratch/kit.tar.gz" | sha256sum -c -
tar -xzf "$scratch/kit.tar.gz" -C "$scratch" kit
mkdir -p "$scratch/model"
cp artifacts/fashion_cnn.safetensors "$scratch/model/"
cat > "$scratch/model/Kitfile" <<'KIT'
manifestVersion: 1.0.0
package:
  name: unsigned-admission-fixture
  version: 1.0.0
model:
  name: FashionCNN
  path: ./fashion_cnn.safetensors
  framework: PyTorch
KIT
# A valid, unsigned copy of the weights: no executable payload or model mutation needed.
"$scratch/kit" pack "$scratch/model" -t localhost:5001/unsigned-modelkit:demo
"$scratch/kit" push --plain-http localhost:5001/unsigned-modelkit:demo
curl -fsS -D "$out/manifest-headers.txt" \
  -H 'Accept: application/vnd.oci.image.manifest.v1+json, application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.v2+json' \
  http://127.0.0.1:5001/v2/unsigned-modelkit/manifests/demo > "$out/unsigned-manifest.json"
digest="sha256:$(sha256sum "$out/unsigned-manifest.json" | cut -d' ' -f1)"
grep -iF "Docker-Content-Digest: $digest" "$out/manifest-headers.txt"
curl -fsS "http://127.0.0.1:5001/v2/unsigned-modelkit/manifests/$digest" \
  -H 'Accept: application/vnd.oci.image.manifest.v1+json, application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.v2+json' >/dev/null
export MODEL_REF="registry.registry-test.svc.cluster.local:5000/unsigned-modelkit@$digest"
printf '%s\n' "$MODEL_REF" > "$out/model-reference.txt"
python3 - <<'PY'
import json
import os
import runpy
from pathlib import Path
out=Path("reports/admission-ci")
cfg=json.loads(Path("security/modelkit_verifier/release-config.json").read_text(encoding="utf-8-sig"))
ref=os.environ["MODEL_REF"]
g=runpy.run_path("deployment/final/render.py")
policy=g["image_policy"](
    "verify-unsigned-modelkit-review",
    "object.spec.initContainers.filter(c, c.name == 'modelkit-init').map(c, c.env.filter(e, e.name == 'MODELKIT_REF')[0].value)",
    "modelkits", ref.split("@")[0], cfg["expected_identity"])
policy["spec"]["matchConstraints"]["namespaceSelector"]={"matchLabels":{"kubernetes.io/metadata.name":"secure-ml-review"}}
# HTTP registry exception applies ONLY to this disposable cluster and test policy.
policy["spec"]["credentials"]={"allowInsecureRegistry":True}
pod={"apiVersion":"v1","kind":"Pod","metadata":{"name":"unsigned-modelkit-test","namespace":"secure-ml-review"},
     "spec":{"restartPolicy":"Never","initContainers":[{"name":"modelkit-init","image":"nginx:alpine","env":[{"name":"MODELKIT_REF","value":ref}]}],"containers":[{"name":"test-container","image":"nginx:alpine"}]}}
for name,obj in (("policy",policy),("pod",pod)):
    (out/(name+".json")).write_text(json.dumps(obj,indent=2)+"\n")
PY
kubectl apply --dry-run=server -f "$out/policy.json"
kubectl apply -f "$out/policy.json"
kubectl wait --for=jsonpath='{.status.conditionStatus.ready}'=true imagevalidatingpolicy/verify-unsigned-modelkit-review --timeout=120s
# Failure must come from the targeted signature policy, not API errors, missing manifests or DNS/TLS.
set +e
kubectl apply --dry-run=server -f "$out/pod.json" > "$out/unsigned-denial.txt" 2>&1
rc=$?
set -e
cat "$out/unsigned-denial.txt"
test "$rc" -ne 0
grep -F 'verify-unsigned-modelkit-review' "$out/unsigned-denial.txt"
grep -Ei 'no signatures found|no matching attestations|no matching signatures|signature[^:]*not found|signature[^:]*does not exist' "$out/unsigned-denial.txt"
if grep -Ei 'i/o timeout|connection refused|no such host|certificate signed by unknown authority|server gave HTTP response to HTTPS client' "$out/unsigned-denial.txt"; then
    echo "Registry or network failure does not establish signature enforcement" >&2
    exit 1
fi
echo "PASS: a real unsigned ModelKit was refused at admission" | tee "$out/result.txt"
