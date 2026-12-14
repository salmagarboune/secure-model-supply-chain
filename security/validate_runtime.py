import json
import sys
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

REPORT = ROOT / "reports/runtime/runtime-trivy.json"

EXCEPTIONS = (
    ROOT / "security/runtime-vulnerability-exceptions.json"
)

OUTPUT = (
    ROOT / "reports/runtime/vulnerability-summary.json"
)


def read_json(path):
    return json.loads(
        path.read_text(encoding="utf-8-sig")
    )


def exception_matches(vulnerability, exception):

    if vulnerability.get("Severity") != "HIGH":
        return False

    if vulnerability.get("FixedVersion"):
        return False

    try:
        expiry = date.fromisoformat(exception["expires"])
    except (KeyError, ValueError, TypeError):
        return False

    if expiry < date.today():
        return False

    if not str(exception.get("approved_by", "")).strip():
        return False

    if not str(exception.get("reason", "")).strip():
        return False

    return (
        exception.get("vulnerability_id")
        == vulnerability.get("VulnerabilityID")

        and exception.get("package")
        == vulnerability.get("PkgName")

        and exception.get("installed_version")
        == vulnerability.get("InstalledVersion")

        and exception.get("severity") == "HIGH"
    )


def main():

    report = read_json(REPORT)
    exceptions = read_json(EXCEPTIONS)["exceptions"]

    results = report.get("Results", [])

    classes = {
        result.get("Class")
        for result in results
    }

    if not {"os-pkgs", "lang-pkgs"} <= classes:
        raise SystemExit("DENIED: Incomplete scan coverage")

    findings = [
        vulnerability
        for result in results
        for vulnerability in (
            result.get("Vulnerabilities") or []
        )
    ]

    blocked = []
    accepted = []

    for vulnerability in findings:

        severity = vulnerability.get("Severity")

        if severity == "CRITICAL":
            blocked.append(vulnerability)

        elif severity == "HIGH":

            if any(
                exception_matches(vulnerability, exception)
                for exception in exceptions
            ):
                accepted.append(vulnerability)
            else:
                blocked.append(vulnerability)

    summary = {
        "total_findings": len(findings),
        "critical": sum(
            v.get("Severity") == "CRITICAL"
            for v in findings
        ),
        "fixable_high": sum(
            v.get("Severity") == "HIGH"
            and bool(v.get("FixedVersion"))
            for v in findings
        ),
        "accepted_high": len(accepted),
        "blocked_findings": len(blocked),
        "passed": not blocked,
        "decision": (
            "DENIED" if blocked else
            "APPROVED_WITH_EXCEPTIONS" if accepted else
            "APPROVED"
        ),
        "exceptions_used": accepted,
        "blocked_details": blocked
    }

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    OUTPUT.write_text(
        json.dumps(summary, indent=4),
        encoding="utf-8"
    )

    print("===== RUNTIME SECURITY POLICY =====")

    for key, value in summary.items():
        if key not in (
            "exceptions_used",
            "blocked_details"
        ):
            print(f"{key}: {value}")

    for vulnerability in blocked:
        print(
            "[BLOCKED]",
            vulnerability.get("VulnerabilityID"),
            vulnerability.get("PkgName"),
            vulnerability.get("InstalledVersion")
        )

    if blocked:
        print("RUNTIME RELEASE DENIED")
        return 1

    if accepted:
        print("APPROVED WITH DOCUMENTED EXCEPTIONS")
    else:
        print("RUNTIME SECURITY GATE PASSED")

    return 0


if __name__ == "__main__":
    sys.exit(main())
