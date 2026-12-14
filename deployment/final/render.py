"""Render digest-specific KServe/Kyverno JSON; run from repository root."""
import argparse
import copy
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
SERVING_REPO = "ghcr.io/salmagarboune/fashion-serving"
IDENTITY = ("https://github.com/salmagarboune/secure-model-supply-chain/"
            ".github/workflows/release-serving.yml@refs/heads/main")
ISSUER = "https://token.actions.githubusercontent.com"
NS = "secure-ml"
INIT = "modelkit-init"
PRED = "kserve-container"

def digest_ref(ref, repo):
    if not re.fullmatch(re.escape(repo) + r"@sha256:[a-f0-9]{64}", ref):
        raise ValueError(f"Expected immutable reference for {repo}")
    return ref

def obj(api, kind, name, spec, namespace=None):
    meta = {"name": name}
    if namespace: meta["namespace"] = namespace
    return {"apiVersion": api, "kind": kind, "metadata": meta, "spec": spec}

def policy(name, kind, validations, **extra):
    return obj("policies.kyverno.io/v1", kind, name, {
        "validationActions": ["Deny"], "failurePolicy": "Fail",
        "evaluation": {"background": {"enabled": False}},
        "matchConstraints": {
            "namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": NS}},
            "resourceRules": [{"apiGroups": [""], "apiVersions": ["v1"],
                "operations": ["CREATE", "UPDATE"], "resources": ["pods"]}]},
        "validations": validations, **extra})

def image_policy(name, extractor, name_key, repo, identity):
    return policy(name, "ImageValidatingPolicy",
                  [{"expression": f"images.{name_key}.size() > 0 && images.{name_key}.all(i, verifyImageSignatures(i, [attestors.trusted]) > 0)",
                    "message": f"{name}: trusted Cosign signature required"}],
                  images=[{"name": name_key, "expression": extractor}],
                  matchImageReferences=[{"glob": repo+"*"}],
                  validationConfigurations={"mutateDigest": False, "verifyDigest": True, "required": True},
                  credentials={"secrets": ["ghcr-read"]},
                  attestors=[{"name": "trusted", "cosign": {"keyless": {
                      "identities": [{"issuer": ISSUER, "subject": identity}]},
                      "ctlog": {"url": "https://rekor.sigstore.dev"}}}],
                  webhookConfiguration={"timeoutSeconds": 30})

def build(cfg, serving_ref):
    model_repo = cfg["image"]
    model_ref = digest_ref(model_repo+"@"+cfg["digest"], model_repo)
    digest_ref(serving_ref, SERVING_REPO)
    h = cfg["expected_model_sha256"]
    if not re.fullmatch(r"[a-f0-9]{64}", h): raise ValueError("Invalid weight hash")
    if cfg["version"] != "1.2.0" or cfg["expected_issuer"] != ISSUER:
        raise ValueError("Unexpected model release")
    sec = {"runAsNonRoot": True, "runAsUser": 10001, "runAsGroup": 10001,
           "allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True,
           "capabilities": {"drop": ["ALL"]}}
    model_env = [{"name": "MODELKIT_REF", "value": model_ref},
                 {"name": "EXPECTED_MODEL_SHA256", "value": h}]
    init_cmd = ["python", "/app/modelkit-init/fetch_verified_model.py"]
    init = {"name": INIT, "image": serving_ref, "command": init_cmd,
            "env": model_env + [{"name": "HOME", "value": "/work"},
                               {"name": "DOCKER_CONFIG", "value": "/registry"},
                               {"name": "XDG_CACHE_HOME", "value": "/work/.cache"}],
            "securityContext": sec,
            "resources": {"requests": {"cpu": "100m", "memory": "128Mi"}, "limits": {"cpu": "1", "memory": "512Mi"}},
            "volumeMounts": [{"name": "verified-model", "mountPath": "/models"},
                             {"name": "work", "mountPath": "/work"},
                             {"name": "tmp", "mountPath": "/tmp"},
                             {"name": "registry", "mountPath": "/registry", "readOnly": True}]}
    pred = {"name": PRED, "image": serving_ref,
            "env": [{"name": "EXPECTED_MODEL_SHA256", "value": h}],
            "ports": [{"containerPort": 8080}],
            "securityContext": sec,
            "resources": {"requests": {"cpu": "100m", "memory": "256Mi"}, "limits": {"cpu": "1", "memory": "1Gi"}},
            "readinessProbe": {"httpGet": {"path": "/v2/health/ready", "port": 8080}, "periodSeconds": 5, "failureThreshold": 12},
            "livenessProbe": {"httpGet": {"path": "/v2/health/live", "port": 8080}, "periodSeconds": 15, "failureThreshold": 6},
            "volumeMounts": [{"name": "verified-model", "mountPath": "/models", "readOnly": True},
                             {"name": "tmp", "mountPath": "/tmp"}]}
    podspec = {"imagePullSecrets": [{"name": "ghcr-read"}],
               "automountServiceAccountToken": False,
               "securityContext": {"fsGroup": 10001, "seccompProfile": {"type": "RuntimeDefault"}},
               "initContainers": [init], "containers": [pred],
               "volumes": [{"name": "verified-model", "emptyDir": {"sizeLimit": "20Mi"}},
                           {"name": "work", "emptyDir": {"sizeLimit": "512Mi"}},
                           {"name": "tmp", "emptyDir": {"sizeLimit": "256Mi"}},
                           {"name": "registry", "secret": {"secretName": "ghcr-read",
                              "items": [{"key": ".dockerconfigjson", "path": "config.json"}]}}]}
    isvc = obj("serving.kserve.io/v1beta1", "InferenceService", "fashion-cnn",
               {"predictor": {"minReplicas": 1, "maxReplicas": 1, **podspec}}, NS)
    isvc["metadata"]["annotations"] = {"serving.kserve.io/deploymentMode": "Standard"}
    # This intentionally guards the one-service demo namespace.
    # Match references to the actual init environment, not an unrelated annotation.
    shape = ("object.spec.containers.size() == 1 && object.spec.containers[0].name == 'kserve-container' && "
             "has(object.spec.initContainers) && object.spec.initContainers.size() == 1 && "
             "object.spec.initContainers[0].name == 'modelkit-init' && "
             "(!has(object.spec.ephemeralContainers) || object.spec.ephemeralContainers.size() == 0)")
    binding = ("object.spec.containers[0].image == '" + serving_ref + "' && "
               "object.spec.initContainers[0].image == object.spec.containers[0].image && "
               "object.spec.initContainers[0].command == ['python', '/app/modelkit-init/fetch_verified_model.py'] && "
               "(!has(object.spec.initContainers[0].args) || object.spec.initContainers[0].args.size() == 0) && "
               "(!has(object.spec.containers[0].command) || object.spec.containers[0].command.size() == 0) && "
               "(!has(object.spec.containers[0].args) || object.spec.containers[0].args.size() == 0) && "
               "object.spec.initContainers[0].env.filter(e, e.name == 'MODELKIT_REF').size() == 1 && "
               "object.spec.initContainers[0].env.filter(e, e.name == 'MODELKIT_REF').all(e, has(e.value) && e.value == '" +
               model_ref + "') && "
               "object.spec.initContainers[0].env.filter(e, e.name == 'EXPECTED_MODEL_SHA256').size() == 1 && "
               "object.spec.initContainers[0].env.filter(e, e.name == 'EXPECTED_MODEL_SHA256').all(e, has(e.value) && e.value == '" + h + "') && "
               "object.spec.containers[0].env.filter(e, e.name == 'EXPECTED_MODEL_SHA256').size() == 1 && "
               "object.spec.containers[0].env.filter(e, e.name == 'EXPECTED_MODEL_SHA256').all(e, has(e.value) && e.value == '" + h + "') && "
               "(!has(object.spec.containers[0].envFrom) || object.spec.containers[0].envFrom.size() == 0) && "
               "(!has(object.spec.initContainers[0].envFrom) || object.spec.initContainers[0].envFrom.size() == 0)")
    mounts = ("object.spec.volumes.size() == 4 && object.spec.volumes.all(v, "
               "(v.name in ['verified-model','work','tmp'] && has(v.emptyDir)) || "
               "(v.name == 'registry' && has(v.secret) && v.secret.secretName == 'ghcr-read')) && "
              "object.spec.volumes.exists(v, v.name == 'verified-model' && has(v.emptyDir)) && "
              "object.spec.volumes.exists(v, v.name == 'registry' && has(v.secret) && v.secret.secretName == 'ghcr-read') && "
              "object.spec.containers[0].volumeMounts.exists(m, m.name == 'verified-model' && m.mountPath == '/models' && has(m.readOnly) && m.readOnly) && "
              "object.spec.containers[0].volumeMounts.all(m, m.name in ['verified-model','tmp']) && "
              "object.spec.initContainers[0].volumeMounts.exists(m, m.name == 'verified-model' && m.mountPath == '/models')")
    hardening = (
        "(!has(object.spec.hostNetwork) || !object.spec.hostNetwork) && "
        "(!has(object.spec.hostPID) || !object.spec.hostPID) && "
        "(!has(object.spec.hostIPC) || !object.spec.hostIPC) && "
        "has(object.spec.automountServiceAccountToken) && !object.spec.automountServiceAccountToken && "
        "has(object.spec.securityContext) && object.spec.securityContext.fsGroup == 10001 && object.spec.securityContext.seccompProfile.type == 'RuntimeDefault' && "
        "object.spec.containers.all(c, c.securityContext.runAsNonRoot && "
        "c.securityContext.runAsUser == 10001 && c.securityContext.runAsGroup == 10001 && !c.securityContext.allowPrivilegeEscalation && "
        "c.securityContext.readOnlyRootFilesystem && (!has(c.securityContext.privileged) || !c.securityContext.privileged) && "
        "c.securityContext.capabilities.drop.exists(x, x == 'ALL') && (!has(c.securityContext.capabilities.add) || c.securityContext.capabilities.add.size() == 0)) && "
        "object.spec.initContainers.all(c, c.securityContext.runAsNonRoot && "
        "c.securityContext.runAsUser == 10001 && c.securityContext.runAsGroup == 10001 && !c.securityContext.allowPrivilegeEscalation && "
        "c.securityContext.readOnlyRootFilesystem && (!has(c.securityContext.privileged) || !c.securityContext.privileged) && "
        "c.securityContext.capabilities.drop.exists(x, x == 'ALL') && (!has(c.securityContext.capabilities.add) || c.securityContext.capabilities.add.size() == 0)) && "
        "object.spec.containers[0].env.all(e, e.name == 'EXPECTED_MODEL_SHA256') && "
        "object.spec.initContainers[0].env.all(e, "
        "e.name in ['MODELKIT_REF','EXPECTED_MODEL_SHA256'] || "
        "(e.name == 'HOME' && e.value == '/work') || "
        "(e.name == 'DOCKER_CONFIG' && e.value == '/registry') || "
        "(e.name == 'XDG_CACHE_HOME' && e.value == '/work/.cache')) && "
        "object.spec.containers[0].volumeMounts.all(m, "
        "(m.name == 'verified-model' && m.mountPath == '/models' && m.readOnly) || "
        "(m.name == 'tmp' && m.mountPath == '/tmp')) && "
        "object.spec.initContainers[0].volumeMounts.all(m, "
        "(m.name == 'verified-model' && m.mountPath == '/models') || "
        "(m.name == 'work' && m.mountPath == '/work') || "
        "(m.name == 'tmp' && m.mountPath == '/tmp') || "
        "(m.name == 'registry' && m.mountPath == '/registry' && m.readOnly))"
    )
    guard = policy("require-verified-modelkit-pod", "ValidatingPolicy", [
        {"expression": shape, "message": "One approved initializer and one serving container are required"},
        {"expression": shape + " && " + binding, "message": "Invalid serving image, model reference, command or expected model hash"},
        {"expression": shape + " && " + mounts, "message": "Invalid shared model storage"},
        {"expression": shape + " && " + hardening, "message": "Unsafe pod settings"}])
    guard["spec"]["matchConstraints"]["resourceRules"][0]["resources"].append("pods/ephemeralcontainers")
    serving = image_policy("verify-serving-signatures",
        "object.spec.containers.map(c, c.image) + (has(object.spec.initContainers) ? object.spec.initContainers.map(c, c.image) : [])",
        "serving", SERVING_REPO, IDENTITY)
    model = image_policy("verify-modelkit-signature",
        "has(object.spec.initContainers) ? object.spec.initContainers.filter(c, c.name == 'modelkit-init').map(c, c.env.filter(e, e.name == 'MODELKIT_REF')[0].value) : []",
        "modelkits", model_repo, cfg["expected_identity"])
    pod = obj("v1", "Pod", "admission-positive", copy.deepcopy(podspec), NS)
    return guard, serving, model, isvc, pod

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--serving-ref", required=True)
    p.add_argument("--unsigned-model-ref", help="Real unsigned OCI digest in the same ModelKit repository")
    p.add_argument("--unsigned-serving-ref", help="Real unsigned OCI digest in the same serving repository")
    args=p.parse_args()
    cfg=json.loads((ROOT/"security/modelkit_verifier/release-config.json").read_text(encoding="utf-8-sig"))
    guard, serving, model, isvc, pod=build(cfg,args.serving_ref)
    out=ROOT/"deployment/final/generated"
    out.mkdir(exist_ok=True)
    files={"01-guard":guard,"02-serving-signatures":serving,"03-modelkit-signature":model,
           "04-inferenceservice":isvc,"test-positive":pod}
    bad=copy.deepcopy(pod)
    bad["metadata"]["name"]="admission-mutable"
    bad["spec"]["containers"][0]["image"]=SERVING_REPO+":latest"
    files["test-mutable"]=bad
    # The unsigned tests use REAL references, never made-up digests.
    if args.unsigned_model_ref:
        ref=digest_ref(args.unsigned_model_ref,cfg["image"])
        if ref==cfg["image"]+"@"+cfg["digest"]: raise ValueError("Must use a different model")
        bad=copy.deepcopy(pod); bad["metadata"]["name"]="admission-unsigned-model"
        bad["spec"]["initContainers"][0]["env"][0]["value"]=ref
        files["test-unsigned-model"]=bad
    if args.unsigned_serving_ref:
        ref=digest_ref(args.unsigned_serving_ref,SERVING_REPO)
        if ref==args.serving_ref: raise ValueError("Must use a different serving image")
        bad=copy.deepcopy(pod); bad["metadata"]["name"]="admission-unsigned-serving"
        for c in bad["spec"]["containers"]+bad["spec"]["initContainers"]: c["image"]=ref
        files["test-unsigned-serving"]=bad
    for name,data in files.items():
        (out/(name+".json")).write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
    print("Rendered", len(files), "manifests in deployment/final/generated")
    print("Only apply 01, 02, 03 and 04. Negative tests: SERVER DRY RUN ONLY.")

if __name__=="__main__":
    main()
