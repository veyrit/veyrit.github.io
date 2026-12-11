"""Offline evidence tests exercise binary and cross-artifact checks independently of HTML."""
from hashlib import sha256
import json
import struct
import zlib

from support import SiteTest
from registry import load_registry
from samples_gate import parse_json, preview, verify_png, verify_samples, workbook


class SampleTests(SiteTest):
    def setUp(self):
        super().setUp()
        self.projects = load_registry(self.root)
        self.manifest = self.root / "data/samples_manifest.json"
        self.samples = self.site / "assets/samples"
        self.evidence = self.site / "assets/evidence"

    def blobs(self, slug):
        return {path.name: path.read_bytes() for path in (self.samples / slug).iterdir()}

    def test_complete_set(self):
        files, records, previews = verify_samples(self.root, self.projects)
        self.assertEqual(len(files), 38)
        self.assertEqual(set(records), {p["slug"] for p in self.projects})
        self.assertEqual(set(previews), set(records))
        for project, count in zip(self.projects, (4, 3, 2, 2, 4, 2, 5, 4), strict=True):
            slug = project["slug"]
            self.assertEqual(len(records[slug]), count)
            for item in records[slug]:
                self.assertEqual(item["release_commit"], project["release_commit"])
                content = files[f'assets/samples/{slug}/{item["filename"]}']
                self.assertEqual(len(content), item["bytes"])
                self.assertEqual(sha256(content).hexdigest(), item["sha256"])
            caption, headers, rows = previews[slug]
            self.assertTrue(caption and headers and rows)
            for row in rows:
                self.assertEqual(len(row), len(headers))

    def test_sample_digest(self):
        data = json.loads(self.manifest.read_bytes())
        data["samples"][0]["sha256"] = "0" * 64
        self.manifest.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "sample digest"):
            verify_samples(self.root, self.projects)

    def test_xlsx_tamper(self):
        path = self.samples / "reconciliation-engine/reconciliation.xlsx"
        raw = bytearray(path.read_bytes())
        raw[len(raw) // 2] ^= 1
        path.write_bytes(raw)
        with self.assertRaises(ValueError):
            verify_samples(self.root, self.projects)

    def test_openxml_cells(self):
        slug = "reconciliation-engine"
        blobs = self.blobs(slug)
        sheets = workbook(blobs["reconciliation.xlsx"])
        self.assertEqual(sheets["Summary"]["B6"], "678")
        self.assertEqual(sheets["Outcomes"]["E3"], "63")
        self.assertEqual(sheets["Source rows"]["D2"], "125.40")
        _, _, rows = preview(slug, blobs)
        visible = " ".join(str(cell) for row in rows for cell in row)
        for term in ("TX-101", "$125.40", "TX-102", "+$0.63", "TX-103", "$16.05",
                     "TX-104", "$9.90", "$180.15", "$173.37", "+$6.78"):
            self.assertIn(term, visible)

    def test_workbook_bindings(self):
        slug = "reconciliation-engine"
        blobs = self.blobs(slug)
        for name in ("example1-left.csv", "example1-right.csv", "reconciliation.xlsx"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                preview(slug, blobs | {name: blobs[name] + b"\n"})

    def test_invoice_bindings(self):
        slug = "invoice-extraction-pipeline"
        blobs = self.blobs(slug)
        source = blobs["invoice-labeled.pdf"]
        self.assertTrue(source.startswith(b"%PDF-"))
        for name, altered in (("invoice-labeled.pdf", source.replace(b"%PDF-", b"%TXT-", 1)),
                              ("invoice-labeled.pdf", source[:-1] + b" "),
                              ("subtotal-mismatch.txt", blobs["subtotal-mismatch.txt"] + b"\n")):
            with self.subTest(name=name), self.assertRaises(ValueError):
                preview(slug, blobs | {name: altered})

    def test_invoice_manifest_body(self):
        slug = "invoice-extraction-pipeline"
        blobs = self.blobs(slug)
        batch = json.loads(blobs["batch-manifest.json"])
        batch["manifest_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            preview(slug, blobs | {"batch-manifest.json": json.dumps(batch).encode()})

    def test_strict_json(self):
        for bad in (b'{"a":{"x":0,"x":1}}', b'{"x":NaN}', b'{"x":Infinity}', b'{"x":-Infinity}',
                    b'{"x":1e9999}', b'{"x":"\xff"}'):
            with self.subTest(data=bad), self.assertRaises(ValueError):
                parse_json(bad)

    def test_pngs(self):
        for p, (w, h) in zip(self.projects[2:], ((1000, 750), (1200, 900)) + ((1000, 750),) * 4, strict=True):
            for name in ("before", "after"):
                content = (self.evidence / p["slug"] / f"{name}.png").read_bytes()
                verify_png(content, w, h, p[name + "_png_sha256"])

    def test_png_digest(self):
        content = (self.evidence / "ops-pipeline-dashboard/before.png").read_bytes()
        with self.assertRaisesRegex(ValueError, "PNG digest"):
            verify_png(content, 1000, 750, "0" * 64)

    def test_png_dimensions(self):
        content = (self.evidence / "ops-pipeline-dashboard/before.png").read_bytes()
        with self.assertRaisesRegex(ValueError, "PNG dimensions"):
            verify_png(content, 999, 750, self.projects[2]["before_png_sha256"])

    def test_tampered_ihdr_with_valid_crc(self):
        path = self.evidence / "zero-trust-mcp/after.png"
        raw = bytearray(path.read_bytes())
        struct.pack_into(">I", raw, 20, 899)
        struct.pack_into(">I", raw, 29, zlib.crc32(raw[12:29]))
        path.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "PNG dimensions"):
            verify_png(path.read_bytes(), 1200, 900, sha256(raw).hexdigest())

    def test_png_framing(self):
        raw = (self.evidence / "zero-trust-mcp/before.png").read_bytes()
        for altered in (b"!" + raw[1:], raw[:-12], raw + b"tail"):
            with self.subTest(length=len(altered)), self.assertRaises(ValueError):
                verify_png(altered, 1200, 900, sha256(altered).hexdigest())

    def test_audit_chain(self):
        slug = "zero-trust-mcp"
        blobs = self.blobs(slug)
        name = "admitted-session-audit.json"
        obj = parse_json(blobs[name])
        obj["export"]["records"][3]["decision"] = "allow"
        with self.assertRaisesRegex(ValueError, "broken audit chain"):
            preview(slug, blobs | {name: json.dumps(obj).encode()})

    def test_net_value(self):
        slug = "ops-pipeline-dashboard"
        blobs = self.blobs(slug)
        name = "reconciliation-report.json"
        obj = parse_json(blobs[name])
        obj["returns"]["kpis"]["net_cents"] += 1
        with self.assertRaisesRegex(ValueError, "warehouse KPIs"):
            preview(slug, blobs | {name: json.dumps(obj).encode()})

    def test_published_preview(self):
        from html_gate import verify_html
        from verify_site import check_outputs
        path = self.site / "case-studies/reconciliation-engine/index.html"
        html = path.read_text()
        self.assertIn("<td>+$0.63</td>", html)
        path.write_text(html.replace("<td>+$0.63</td>", "<td>+$0.62</td>"))
        with self.assertRaisesRegex(ValueError, "preview"):
            check_outputs(self.root, self.projects, verify_html(self.site))

    def test_download_links(self):
        from html_gate import verify_html
        from verify_site import check_outputs
        path = self.site / "case-studies/zero-trust-mcp/index.html"
        html = path.read_text()
        url = "/assets/samples/zero-trust-mcp/denied-drift-audit.json"
        path.write_text(html.replace(url, url.replace("denied-drift", "admitted-session")))
        with self.assertRaisesRegex(ValueError, "denied-drift"):
            check_outputs(self.root, self.projects, verify_html(self.site))

    def test_utility_png_crcs(self):
        for p in self.projects[4:]:
            for name in ("before", "after"):
                path = self.evidence / p["slug"] / f"{name}.png"
                data = bytearray(path.read_bytes())
                data[len(data) // 2] ^= 1
                with self.subTest(path=path), self.assertRaisesRegex(ValueError, "CRC"):
                    verify_png(data, 1000, 750, sha256(data).hexdigest())

    def test_utility_png_length(self):
        path = self.evidence / "data-qa-harness/after.png"
        path.write_bytes(path.read_bytes()[:-12])
        with self.assertRaisesRegex(ValueError, "wrong PNG size"):
            verify_samples(self.root, self.projects)

    def test_utility_png_identity(self):
        for project in self.projects[4:]:
            paths = self.evidence / project["slug"]
            before = paths / "before.png"
            original = before.read_bytes()
            before.write_bytes((paths / "after.png").read_bytes())
            with self.subTest(slug=project["slug"]), self.assertRaisesRegex(ValueError, "PNG digest"):
                verify_samples(self.root, self.projects)
            before.write_bytes(original)

    def test_board_preview(self):
        from html_gate import verify_html
        from verify_site import check_outputs
        # Isolate the board-specific check from the general intrinsic-size check.
        pages = verify_html(self.site)
        path = self.site / "case-studies/executive-reporting-engine/index.html"
        path.write_text(path.read_text().replace('width="1650"', 'width="1649"'))
        with self.assertRaisesRegex(ValueError, "board preview"):
            check_outputs(self.root, self.projects, pages)

    def test_missing_utility_table(self):
        from html_gate import verify_html
        path = self.site / "case-studies/data-qa-harness/index.html"
        html = path.read_text()
        path.write_text(html[:html.index("<table>")] + html.split("</table>", 1)[1])
        with self.assertRaisesRegex(ValueError, "preview table"):
            verify_html(self.site)
