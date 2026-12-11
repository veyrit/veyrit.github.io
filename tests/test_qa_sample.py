"""U8 evidence checks, including internally rehashed forged summaries."""
from hashlib import sha256
import json
import unittest

from support import ROOT
from qa_sample import qa_preview


class QaTests(unittest.TestCase):
    def setUp(self):
        base = ROOT / "site/assets/samples/data-qa-harness"
        self.files = {p.name: p.read_bytes() for p in base.iterdir()}
        self.receipt = json.loads(self.files["receipt.json"])

    def preview(self):
        self.files["receipt.json"] = json.dumps(self.receipt).encode()
        return qa_preview(self.files)

    def change_report(self, report):
        self.files["report.json"] = json.dumps(report).encode()
        self.receipt["report_sha256"] = sha256(self.files["report.json"]).hexdigest()

    def test_verified_fail_bundle(self):
        caption, columns, rows = self.preview()
        self.assertIn("FAIL · 44 rows · 6 failed rules · 0 warnings", caption)
        self.assertEqual(len(columns), 4)
        self.assertEqual([r[0] for r in rows], ["customers", "orders", "order_items", "shipments"])
        self.assertTrue(all(row[1:3] == ("12", "11") for row in rows))
        self.assertIn("5,455 bps", rows[0][3])
        for finding in ("29.00 vs 28.00", "833 bps", "7,273 bps", "8,333 bps", "7,778 bps"):
            self.assertIn(finding, rows[1][3])

    def test_contract_binding(self):
        self.receipt["contract_raw_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "contract binding"):
            self.preview()

    def test_canonical_contract(self):
        name = "warehouse-release.contract.json"
        contract = json.loads(self.files[name])
        contract["regression_policy"]["table_overrides"]["orders"]["max_missing_keys_bps"] = 900
        self.files[name] = json.dumps(contract).encode()
        self.receipt["contract_raw_bytes"] = len(self.files[name])
        self.receipt["contract_raw_sha256"] = sha256(self.files[name]).hexdigest()
        with self.assertRaisesRegex(ValueError, "contract binding"):
            self.preview()

    def test_report_digest(self):
        self.files["report.json"] += b" "
        with self.assertRaisesRegex(ValueError, "report digest"):
            self.preview()

    def test_summary_digest(self):
        self.files["summary.md"] += b" "
        with self.assertRaisesRegex(ValueError, "summary digest"):
            self.preview()

    def test_markdown_counts(self):
        for key in ("failed_rules", "total_rows", "baseline_sha256", "contract_sha256"):
            with self.subTest(key=key):
                raw = self.files["summary.md"]
                self.files["summary.md"] = raw.replace(f"| {key} | ".encode(), f"| {key} | 0".encode())
                self.receipt["summary_md_sha256"] = sha256(self.files["summary.md"]).hexdigest()
                with self.assertRaisesRegex(ValueError, "Markdown"):
                    self.preview()
                self.files["summary.md"] = raw

    def test_summary_utf8(self):
        self.files["summary.md"] += b"\xff"
        self.receipt["summary_md_sha256"] = sha256(self.files["summary.md"]).hexdigest()
        with self.assertRaises(UnicodeDecodeError):
            self.preview()

    def test_quality_verdict(self):
        self.receipt["exit_code"] = 0
        with self.assertRaisesRegex(ValueError, "dataset FAIL"):
            self.preview()
        self.receipt["exit_code"] = 1
        report = json.loads(self.files["report.json"])
        report["verdict"] = self.receipt["verdict"] = "PASS"
        self.change_report(report)
        self.files["summary.md"] = self.files["summary.md"].replace(b"| FAIL |", b"| PASS |")
        self.receipt["summary_md_sha256"] = sha256(self.files["summary.md"]).hexdigest()
        with self.assertRaisesRegex(ValueError, "dataset FAIL"):
            self.preview()

    def test_receipt_counts(self):
        self.receipt["total_rows"] = 45
        with self.assertRaisesRegex(ValueError, "counts"):
            self.preview()

    def test_report_counts(self):
        report = json.loads(self.files["report.json"])
        report["findings"].pop()
        self.change_report(report)
        with self.assertRaisesRegex(ValueError, "counts"):
            self.preview()

    def test_table_bindings(self):
        self.receipt["inputs"][0]["table_name"] = "orders"
        with self.assertRaisesRegex(ValueError, "table names"):
            self.preview()

    def test_markdown_detail(self):
        raw = self.files["summary.md"]
        for old in (b"12 | 11", b"order_line_balance", b"5455", b"8333"):
            with self.subTest(value=old):
                self.files["summary.md"] = raw.replace(old, b"changed", 1)
                self.receipt["summary_md_sha256"] = sha256(self.files["summary.md"]).hexdigest()
                with self.assertRaisesRegex(ValueError, "Markdown"):
                    self.preview()
