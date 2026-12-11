"""Re-bind tampered files so inner checks are tested independently of manifest digests."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from zipfile import ZipFile

from support import ROOT
from report_sample import PREVIEW, report_preview


class ReportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir="/tmp")
        self.addCleanup(tmp.cleanup)
        source = ROOT / "site/assets/samples/executive-reporting-engine"
        self.folder = shutil.copytree(source, Path(tmp.name) / "report")
        self.files = {p.name: p.read_bytes() for p in self.folder.iterdir()}

    def rebind(self, name, data):
        receipt = json.loads(self.files["receipt.json"])
        receipt["artifacts"][name] = {"bytes": len(data), "sha256": sha256(data).hexdigest()}
        return self.files | {name: data, "receipt.json": json.dumps(receipt).encode()}

    def xlsx_edit(self, part, old, new):
        target = BytesIO()
        with ZipFile(BytesIO(self.files["executive-pack.xlsx"])) as original, ZipFile(target, "w") as edited:
            self.assertIn(old, original.read(part))
            for name in original.namelist():
                data = original.read(name)
                edited.writestr(name, data.replace(old, new, 1) if name == part else data)
        return self.rebind("executive-pack.xlsx", target.getvalue())

    def test_headline(self):
        caption, headers, rows = report_preview(self.files)
        self.assertIn("2026-Q4", caption)
        self.assertEqual(len(rows), 7)
        self.assertEqual(len(headers), 5)
        self.assertEqual(rows[-1], ("Operating Income", "$229,570.00", "$225,700.00", "+$3,870.00", "Favorable"))
        self.assertIn(("Cost of Goods Sold", "$110,750.00", "$109,100.00", "+$1,650.00", "Unfavorable"), rows)

    def test_receipt(self):
        for name in ("summary.json", "executive-pack.pdf", "executive-pack.xlsx"):
            for key, value in (("bytes", 1), ("sha256", "b"*64)):
                with self.subTest(name=name, key=key):
                    receipt = json.loads(self.files["receipt.json"])
                    receipt["artifacts"][name][key] = value
                    with self.assertRaisesRegex(ValueError, "receipt mismatch"):
                        report_preview(self.files | {"receipt.json": json.dumps(receipt).encode()})

    def test_pdf_count(self):
        data = self.files["executive-pack.pdf"].replace(b"/Count 8", b"/Count 7")
        with self.assertRaisesRegex(ValueError, "page count"):
            report_preview(self.rebind("executive-pack.pdf", data))

    def test_pdf_shape(self):
        pdf = self.files["executive-pack.pdf"]
        for altered in (pdf.replace(b"%PDF-1.4", b"%PDF-1.5"), pdf + b"tail", pdf[:-6],
                        pdf.replace(b"792 612", b"612 792", 1)):
            with self.subTest(sha=sha256(altered).hexdigest()), self.assertRaisesRegex(ValueError, "PDF"):
                report_preview(self.rebind("executive-pack.pdf", altered))

    def test_xlsx_headline(self):
        blobs = self.xlsx_edit("xl/worksheets/sheet1.xml", b"229570.00", b"229570.01")
        with self.assertRaisesRegex(ValueError, "worksheet disagrees"):
            report_preview(blobs)

    def test_xlsx_detail(self):
        for n in (2, 3, 4):
            blobs = self.xlsx_edit(f"xl/worksheets/sheet{n}.xml", b"321000.00", b"321000.01")
            with self.subTest(sheet=n), self.assertRaisesRegex(ValueError, "worksheet disagrees"):
                report_preview(blobs)

    def test_xlsx_structure(self):
        for part, old, new in (
                ("xl/workbook.xml", b"Account Detail", b"Unknown"),
                ("xl/styles.xml", b"<styleSheet ", b"<!DOCTYPE styleSheet><styleSheet "),
                ("xl/worksheets/sheet2.xml", b"<v>321000.00", b"<f>1+1</f><v>321000.00")):
            blobs = self.xlsx_edit(part, old, new)
            with self.subTest(part=part), self.assertRaises(ValueError):
                report_preview(blobs)

    def test_variance(self):
        obj = json.loads(self.files["summary.json"])
        obj["headline"]["lines"][0]["vs_budget"]["delta_cents"] += 1
        with self.assertRaisesRegex(ValueError, "variance"):
            report_preview(self.rebind("summary.json", json.dumps(obj).encode()))

    def test_preview_crc(self):
        raw = bytearray(self.files[PREVIEW])
        raw[29] ^= 1
        with self.assertRaisesRegex(ValueError, "CRC"):
            report_preview(self.files | {PREVIEW: bytes(raw)})

    def test_preview_dimensions(self):
        raw = self.files[PREVIEW]
        self.assertEqual(raw[16:24], (1650).to_bytes(4) + (1275).to_bytes(4))
        with self.assertRaisesRegex(ValueError, "PNG dimensions"):
            report_preview(self.files | {PREVIEW: raw[:16] + (1000).to_bytes(4) + raw[20:]})
