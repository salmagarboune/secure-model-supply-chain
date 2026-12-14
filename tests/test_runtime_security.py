"""Deterministic gate tests; fake CVEs are confined to unit-test fixtures."""
from datetime import date
import runpy
from pathlib import Path
import unittest

m = runpy.run_path(str(Path(__file__).resolve().parents[1] / "security/validate_runtime.py"))
vuln = {"Severity": "HIGH", "VulnerabilityID": "TEST-ONLY", "PkgName": "example",
        "InstalledVersion": "1", "FixedVersion": ""}
approval = {"scope": "base-runtime", "severity": "HIGH", "vulnerability_id": "TEST-ONLY",
            "package": "example", "installed_version": "1", "expires": "2027-01-01",
            "approved_by": "unit-test fixture", "reason": "fixture", "compensating_controls": "fixture",
            "review_evidence": "fixture"}
today = date(2026, 12, 14)

def report(v):
    return {"Results": [{"Class": "os-pkgs", "Vulnerabilities": [v]},
                        {"Class": "lang-pkgs", "Vulnerabilities": []}]}

class RuntimeGateTests(unittest.TestCase):
    def evaluate(self, v=vuln, rules=(), scope="base-runtime"):
        return m["evaluate"](report(v), list(rules), scope, today)

    def test_unapproved_high_denied(self):
        self.assertFalse(self.evaluate()["passed"])

    def test_explicit_matching_exception_is_not_remediation(self):
        out = self.evaluate(rules=[approval])
        self.assertEqual(out["decision"], "APPROVED_WITH_EXCEPTIONS")

    def test_base_approval_does_not_authorize_final_image(self):
        self.assertFalse(self.evaluate(rules=[approval], scope="final-serving")["passed"])

    def test_critical_always_denied(self):
        self.assertFalse(self.evaluate({**vuln, "Severity":"CRITICAL"}, [approval])["passed"])

    def test_fixable_high_always_denied(self):
        self.assertFalse(self.evaluate({**vuln, "FixedVersion":"2"}, [approval])["passed"])

    def test_expiration_and_version_match(self):
        for change in [{"expires":"2026-12-13"}, {"installed_version":"2"},
                       {"compensating_controls":""}, {"review_evidence":""}]:
            self.assertFalse(self.evaluate(rules=[{**approval, **change}])["passed"])

    def test_incomplete_scan_denied(self):
        with self.assertRaises(ValueError):
            m["evaluate"]({"Results":[{"Class":"os-pkgs"}]}, [])

    def test_archive_layer_binding(self):
        layers = ["sha256:"+"a"*64]
        inspect = [{"RootFS":{"Layers":layers}}]
        self.assertEqual(m["verify_layers"]({"Metadata":{"DiffIDs":layers}},inspect), layers)
        with self.assertRaises(ValueError):
            m["verify_layers"]({"Metadata":{"DiffIDs":[]}},inspect)

if __name__ == "__main__":
    unittest.main()
