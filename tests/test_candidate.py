"""Exercise fail-closed aggregation without recursively invoking the test runner."""
import json
import unittest
from unittest.mock import patch

from support import ROOT
import verify_candidate as candidate


class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.total = len(candidate.MUTATIONS)
        self.results = ["Clean control passed with 200 tests"]
        self.results.extend(f"KILLED {module} {test} ran=1 failures=1 errors=0"
                            for module, _, _, test in candidate.MUTATIONS)
        self.results.append(f"MUTATIONS PASS {self.total}/{self.total}; clean controls passed before and after")

    def test_incomplete_mutants(self):
        self.assertEqual(candidate.check_mutations(self.results, 200), self.total)
        for old, new in (("ran=1", "ran=0"), ("errors=0", "errors=1"), ("failures=1", "failures=0")):
            lines = self.results.copy()
            lines[1] = lines[1].replace(old, new)
            with self.subTest(result=new), self.assertRaises(ValueError):
                candidate.check_mutations(lines, 200)
        for lines in (self.results[1:], self.results[:-1], self.results[:2] + self.results[3:]):
            with self.assertRaises(ValueError):
                candidate.check_mutations(lines, 200)

    def test_gate_order(self):
        calls = []
        def tests():
            calls.append("discovery")
            return 200

        def run(script):
            calls.append(script)
            if script == "verify_mutations.py":
                return self.results
            if script == "verify_site.py":
                return [json.dumps({"files": 75, "web_mp4": 8}), "SITE GATES PASS"]
            return [json.dumps({"http_routes_verified": 73, "range_videos_verified": 8}), "HTTP RANGE GATES PASS"]

        with patch.object(candidate, "discover", tests), patch.object(candidate, "run", run):
            with self.assertRaisesRegex(ValueError, "inventories disagree"):
                candidate.verify()
        self.assertEqual(calls, ["discovery", "verify_mutations.py", "verify_site.py", "http_range_gate.py"])

    def test_gate_stops(self):
        with patch.object(candidate, "discover", return_value=200), patch.object(candidate, "run", return_value=[]) as run:
            with self.assertRaisesRegex(ValueError, "controls incomplete"):
                candidate.verify()
            run.assert_called_once_with("verify_mutations.py")

    def test_report_marker(self):
        for lines in (["{}"], ["{}", "FAIL"], ["junk", "{}", "PASS"], ['{"x":1,"x":2}', "PASS"]):
            with patch.object(candidate, "run", return_value=lines), self.assertRaises(ValueError):
                candidate.report("example", "PASS")

    def test_ci(self):
        workflows = ROOT / ".github/workflows"
        gate = "run: python -I -B scripts/verify_candidate.py"
        self.assertIn(gate, (workflows / "tests.yml").read_text())
        pages = (workflows / "pages.yml").read_text()
        self.assertNotIn("pull_request", pages)
        self.assertIn("uses: ./.github/workflows/secret-scan.yml", pages)
        self.assertIn("workflow_call", (workflows / "secret-scan.yml").read_text())
        self.assertLess(pages.index("needs: secret_scan"), pages.index(gate))
        self.assertLess(pages.index(gate), pages.index("actions/upload-pages-artifact@"))
        self.assertIn("needs: verify_and_bundle", pages)
