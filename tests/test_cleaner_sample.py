"""Exercise the inner scramble checks even when the receipt has been rehashed."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from zipfile import ZipFile

from support import ROOT
from samples_gate import preview

SLUG = "data-cleaner-scrambler"


class CleanerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir="/tmp")
        self.addCleanup(tmp.cleanup)
        directory = shutil.copytree(ROOT / "site/assets/samples" / SLUG, Path(tmp.name) / "orders")
        self.files = {p.name: p.read_bytes() for p in directory.iterdir()}

    def edit(self, name, data):
        receipt = json.loads(self.files["receipt.json"])
        receipt["outputs"][name.replace(".", "_")] = dict(bytes=len(data), sha256=sha256(data).hexdigest())
        return self.files | {name: data, "receipt.json": json.dumps(receipt).encode()}

    def sheet_edit(self, sheet, old, new):
        output = BytesIO()
        part = f"xl/worksheets/sheet{sheet}.xml"
        with ZipFile(BytesIO(self.files["workbook.xlsx"])) as src, ZipFile(output, "w") as dst:
            self.assertIn(old, src.read(part))
            for name in src.namelist():
                raw = src.read(name)
                dst.writestr(name, raw.replace(old, new, 1) if name == part else raw)
        return self.edit("workbook.xlsx", output.getvalue())

    def test_orders(self):
        _, headers, rows = preview(SLUG, self.files)
        self.assertEqual(len(headers), 3)
        self.assertEqual(rows[0], ("Orders", "20 input rows", "16 accepted · 4 quarantined"))
        self.assertEqual(rows[1][1:], ("2006-08-07 → 2006-08-09", "36.00 + 8.00 = 44.00"))
        self.assertEqual([r[0] for r in rows[2:]], [f"Source row {i}" for i in (5, 8, 13, 16)])

    def test_receipt(self):
        for output in ("scrambled_csv", "quarantine_csv", "workbook_xlsx"):
            for key, value in (("bytes", 0), ("sha256", "0" * 64)):
                receipt = json.loads(self.files["receipt.json"])
                receipt["outputs"][output][key] = value
                with self.subTest(output=output, key=key), self.assertRaisesRegex(ValueError, "receipt binding"):
                    preview(SLUG, self.files | {"receipt.json": json.dumps(receipt).encode()})

    def test_receipt_counts(self):
        for field in ("counts", "quarantine_counts_by_code"):
            receipt = json.loads(self.files["receipt.json"])
            receipt[field].clear()
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "counts mismatch"):
                preview(SLUG, self.files | {"receipt.json": json.dumps(receipt).encode()})

    def test_quarantine_columns(self):
        raw = self.files["quarantine.csv"]
        for edited in (raw.replace(b"row_hmac_sha256", b"raw_cells_json"), raw.replace(b"5,order", b"5,raw,order")):
            with self.subTest(length=len(edited)), self.assertRaisesRegex(ValueError, "columns"):
                preview(SLUG, self.edit("quarantine.csv", edited))

    def test_quarantine_hmac(self):
        raw = self.files["quarantine.csv"]
        hmac = raw.splitlines()[1].split(b",")[-1]
        with self.assertRaisesRegex(ValueError, "quarantine HMAC"):
            preview(SLUG, self.edit("quarantine.csv", raw.replace(hmac, b'["raw"]')))

    def test_quarantine_diagnostics(self):
        raw = self.files["quarantine.csv"].replace(b"Expected a valid date", b"Cell contents")
        with self.assertRaisesRegex(ValueError, "quarantine diagnostics"):
            preview(SLUG, self.edit("quarantine.csv", raw))

    def test_workbook_matches_csv(self):
        for n, old, new in ((1, b"36.00", b"36.01"), (2, b"INVALID_DATE", b"OTHER")):
            with self.subTest(sheet=n), self.assertRaisesRegex(ValueError, "sheet disagrees"):
                preview(SLUG, self.sheet_edit(n, old, new))

    def test_summary(self):
        with self.assertRaisesRegex(ValueError, "summary mismatch"):
            preview(SLUG, self.sheet_edit(3, b"clean_rows", b"other_rows"))

    def test_csv_edit(self):
        raw = self.files["scrambled.csv"].replace(b"44.00", b"45.00", 1)
        with self.assertRaisesRegex(ValueError, "sheet disagrees"):
            preview(SLUG, self.edit("scrambled.csv", raw))

    def test_unsafe_sheet(self):
        for tag in (b"<!DOCTYPE worksheet>", b"<f>1</f>"):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                preview(SLUG, self.sheet_edit(1, b"<sheetData>", b"<sheetData>" + tag))
