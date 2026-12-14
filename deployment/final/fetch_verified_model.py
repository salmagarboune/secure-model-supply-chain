"""Fail closed: verify trusted OCI reference before pulling/unpacking weights."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

APP = Path(__file__).resolve().parent
cfg = json.loads((APP / "release-config.json").read_text(encoding="utf-8-sig"))
ref = cfg["image"] + "@" + cfg["digest"]
expected = cfg["expected_model_sha256"]
if os.environ.get("MODELKIT_REF") != ref:
    raise SystemExit("MODEL USE DENIED: unexpected ModelKit reference")
if os.environ.get("EXPECTED_MODEL_SHA256") != expected:
    raise SystemExit("MODEL USE DENIED: unexpected model SHA-256")
subprocess.run([sys.executable, str(APP / "verify_modelkit.py"), "--pull"],
               cwd=APP, check=True, timeout=180)
dest = Path("/models/fashion_cnn.safetensors")
with tempfile.TemporaryDirectory() as temp:
    subprocess.run(["kit", "unpack", ref, "--model", "--dir", temp],
                   check=True, timeout=180)
    candidates = list(Path(temp).rglob("fashion_cnn.safetensors"))
    if len(candidates) != 1:
        raise SystemExit("MODEL USE DENIED: expected exactly one weight file")
    src = candidates[0]
    if src.is_symlink() or not src.is_file() or src.stat().st_size > 10_000_000:
        raise SystemExit("MODEL USE DENIED: invalid weight file")
    data = src.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise SystemExit("MODEL USE DENIED: SHA-256 mismatch")
    tmp = dest.with_suffix(".pending")
    tmp.write_bytes(data)
    tmp.chmod(0o444)
    tmp.replace(dest)
print("VERIFIED MODEL READY:", expected, flush=True)
