"""Enter a read-only registry credential without printing it or writing it to disk."""
import base64
import getpass
import json
import subprocess

username=input("GitHub username with read access to packages: ").strip()
token=getpass.getpass("GHCR read:packages token (hidden): ")
if not username or not token: raise SystemExit("Missing credentials")
context=subprocess.check_output(["kubectl","config","current-context"],text=True).strip()
if context!="kind-secure-ml": raise SystemExit("Wrong cluster context: "+context)
auth=base64.b64encode((username+":"+token).encode()).decode()
dockerconfig={"auths":{"ghcr.io":{"auth":auth}}}
encoded=base64.b64encode(json.dumps(dockerconfig).encode()).decode()
for namespace in ("secure-ml","kyverno"):
    secret={"apiVersion":"v1","kind":"Secret","metadata":{"name":"ghcr-read","namespace":namespace},
            "type":"kubernetes.io/dockerconfigjson","data":{".dockerconfigjson":encoded}}
    # Server-side apply avoids saving last-applied annotation containing credentials.
    subprocess.run(["kubectl","apply","--server-side","-f","-"],
                   input=json.dumps(secret),text=True,check=True)
print("Registry pull secrets configured in both namespaces.")
