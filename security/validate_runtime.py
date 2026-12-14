"""Fail-closed vulnerability gate. An exception is an explicit, reviewed risk decision."""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports/runtime/runtime-trivy.json"
EXCEPTIONS = ROOT / "security/runtime-vulnerability-exceptions.json"
OUTPUT = ROOT / "reports/runtime/vulnerability-summary.json"
SCOPES = ("base-runtime", "final-serving")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def exception_matches(vulnerability, exception, scope="base-runtime", today=None):
    """Match only one HIGH finding with no known fix and a current scoped approval."""
    if not isinstance(exception, dict):
        return False
    if vulnerability.get("Severity") != "HIGH" or vulnerability.get("FixedVersion"):
        return False
    if exception.get("scope") != scope:
        return False
    try:
        expiry = date.fromisoformat(exception["expires"])
    except (KeyError, ValueError, TypeError):
        return False
    if expiry < (today or date.today()):
        return False
    if not all(isinstance(exception.get(k), str) and exception[k].strip()
               for k in ("approved_by", "reason", "compensating_controls", "review_evidence",
                         "vulnerability_id", "package", "installed_version")):
        return False
    return (
        exception["vulnerability_id"] == vulnerability.get("VulnerabilityID")
        and exception["package"] == vulnerability.get("PkgName")
        and exception["installed_version"] == vulnerability.get("InstalledVersion")
        and exception.get("severity") == "HIGH"
    )


def verify_layers(report, inspect):
    """Trivy archives can re-encode config JSON; compare every uncompressed layer in order."""
    image = inspect[0] if isinstance(inspect, list) and len(inspect) == 1 else None
    expected = image.get("RootFS", {}).get("Layers") if isinstance(image, dict) else None
    actual = report.get("Metadata", {}).get("DiffIDs")
    if (not isinstance(expected, list) or not expected or actual != expected
            or not all(isinstance(x, str) and x.startswith("sha256:") for x in expected)):
        raise ValueError("Scanned layer list does not match the inspected image")
    return expected


def evaluate(report, exceptions, scope="base-runtime", today=None):
    if not isinstance(report, dict) or not isinstance(exceptions, list):
        raise ValueError("Invalid report or exception list")
    results = report.get("Results")
    if not isinstance(results, list) or not all(isinstance(r, dict) for r in results):
        raise ValueError("Invalid scan results")
    if not {"os-pkgs", "lang-pkgs"} <= {r.get("Class") for r in results}:
        raise ValueError("Incomplete scan coverage")
    findings = []
    for result in results:
        values = result.get("Vulnerabilities")
        if values is None:
            continue
        if not isinstance(values, list) or not all(isinstance(v, dict) for v in values):
            raise ValueError("Invalid vulnerability entries")
        findings.extend(values)
    blocked, accepted, approvals = [], [], []
    for vuln in findings:
        severity = vuln.get("Severity")
        if severity == "CRITICAL":
            blocked.append(vuln)
        elif severity == "HIGH":
            match = next((e for e in exceptions if exception_matches(vuln, e, scope, today)), None)
            if match is None:
                blocked.append(vuln)
            else:
                accepted.append(vuln)
                approvals.append(match)
        elif severity not in {"LOW", "MEDIUM", "UNKNOWN"}:
            # Unexpected or missing scanner severity must not silently bypass the gate.
            blocked.append(vuln)
    return {
        "scope": scope,
        "total_findings": len(findings),
        "critical": sum(v.get("Severity") == "CRITICAL" for v in findings),
        "fixable_high": sum(v.get("Severity") == "HIGH" and bool(v.get("FixedVersion")) for v in findings),
        "accepted_high": len(accepted),
        "blocked_findings": len(blocked),
        "passed": not blocked,
        "decision": ("DENIED" if blocked else "APPROVED_WITH_EXCEPTIONS" if accepted else "APPROVED"),
        "exceptions_used": accepted,
        "exception_approvals": approvals,
        "blocked_details": blocked,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=REPORT)
    parser.add_argument("--exceptions", type=Path, default=EXCEPTIONS)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--inspect", type=Path, required=True)
    parser.add_argument("--scope", choices=SCOPES, default="base-runtime")
    args = parser.parse_args()
    try:
        report = read_json(args.report)
        layers = verify_layers(report, read_json(args.inspect))
        config = read_json(args.exceptions)
        if config.get("schema_version") != "1.0":
            raise ValueError("Unsupported exception schema")
        summary = evaluate(report, config["exceptions"], args.scope)
        summary["verified_layers"] = layers
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        summary = {"scope": args.scope, "passed": False, "decision": "DENIED", "error": str(error)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("===== RUNTIME SECURITY POLICY =====")
    for key, value in summary.items():
        if key not in ("exceptions_used", "exception_approvals", "blocked_details", "verified_layers"):
            print(f"{key}: {value}")
    for vulnerability in summary.get("blocked_details", []):
        print("[BLOCKED]", vulnerability.get("VulnerabilityID"), vulnerability.get("PkgName"),
              vulnerability.get("InstalledVersion"))
    if not summary["passed"]:
        print("RUNTIME RELEASE DENIED")
        return 1
    print("APPROVED WITH DOCUMENTED EXCEPTIONS" if summary["accepted_high"] else "RUNTIME SECURITY GATE PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
