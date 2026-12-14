"""Read-only inventory for risk review; does not exploit CVEs or approve exceptions."""
import json
import os
import shutil
import sqlite3
import stat
from pathlib import Path

def file_info(name):
    path = shutil.which(name)
    if path is None:
        return {"present": False}
    mode = Path(path).stat().st_mode
    return {"present": True, "path": path, "setuid": bool(mode & stat.S_ISUID),
            "setgid": bool(mode & stat.S_ISGID)}

status = {}
for line in Path("/proc/self/status").read_text().splitlines():
    if ":" in line:
        key, value = line.split(":", 1)
        if key in ("Uid", "Gid", "CapEff", "CapBnd", "NoNewPrivs", "Seccomp"):
            status[key] = value.strip()
with sqlite3.connect(":memory:") as db:
    compile_options = [r[0] for r in db.execute("PRAGMA compile_options")]
root_mount = next((line.split()[5] for line in Path("/proc/self/mountinfo").read_text().splitlines()
                   if line.split()[4] == "/"), "unknown")
data = {
    "uid": os.getuid(), "gid": os.getgid(), "proc_status": status,
    "root_mount_options": root_mount,
    "executables": {p: file_info(p) for p in
                    ("mount", "umount", "nsenter", "login", "infocmp", "systemd-homed", "perl", "tar")},
    "systemd_homed_paths": {p: Path(p).exists() for p in
                           ("/usr/lib/systemd/systemd-homed", "/run/systemd/userdb", "/run/dbus/system_bus_socket")},
    "sqlite_review_only": {"version": sqlite3.sqlite_version,
                           "compile_options": compile_options,
                           "note": "SQLite imported deliberately by audit, not evidence inference uses it."},
}
print(json.dumps(data, indent=2))
if (data["uid"] != 10001 or data["gid"] != 10001
        or status.get("NoNewPrivs") != "1"
        or status.get("CapEff") != "0000000000000000"
        or status.get("CapBnd") != "0000000000000000"
        or status.get("Seccomp") != "2"
        or "ro" not in root_mount.split(",")):
    raise SystemExit("Controlled review container did not meet the security profile")
