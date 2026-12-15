"""The release pins protect source identities, numeric types and provenance."""
import json

from support import SiteTest
from build_site import diagram_bytes
from registry import load_registry


class RegistryTests(SiteTest):
    def setUp(self):
        super().setUp()
        self.file = self.root / "data/portfolio_registry.json"
        self.data = json.loads(self.file.read_bytes())

    def reject(self, data):
        self.file.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(ValueError):
            load_registry(self.root)

    def test_releases(self):
        items = load_registry(self.root)
        self.assertEqual([p["order"] for p in items], list(range(1, 9)))
        self.assertEqual([p["tier"] for p in items], [1]*4 + [2]*4)
        self.assertEqual([p["version"] for p in items], ["v1.0.0"]*5 + ["v1.0.1", "v1.0.0", "v1.0.1"])
        self.assertEqual([p["runtime_dependencies"] for p in items],
                         [["openpyxl==3.1.5"], ["pypdf==6.21.4"]] + [[]]*6)
        self.assertEqual(items[0]["mutations_killed"], 4)
        self.assertEqual(items[1]["extra_cli_checks"], 151)
        self.assertEqual(sum(p["tests_passed"] for p in items), 2834)
        self.assertEqual(sum(p["mutations_killed"] for p in items), 1206)
        for p in items:
            self.assertGreater(len(diagram_bytes(self.site, p)), 0)

    def test_shape(self):
        items = self.data["projects"]
        for bad in [None, [], {}, "unexpected", items[:7], items[::-1], items + items[:1],
                    [items[1]] + items[1:], [None] + items[1:]]:
            with self.subTest(shape=type(bad)):
                self.reject({"projects": bad})
        self.reject(items)
        self.reject({"projects": items, "secret": False})

    def test_duplicate_key(self):
        self.file.write_text(self.file.read_text().replace('"tier": 1', '"tier": 2, "tier": 1', 1))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            load_registry(self.root)

    def test_field_types(self):
        for key, value in (("tests_passed", True), ("order", 1.0), ("tier", 2), ("release_tree", ""),
                           ("wheel_sha256", "f"*63), ("release_commit", "g"*40),
                           ("architecture_svg_sha256", None), ("version", "v1.0.1")):
            with self.subTest(key=key):
                data = json.loads(json.dumps(self.data))
                data["projects"][0][key] = value
                self.reject(data)

    def test_valid_shape_wrong_evidence(self):
        data = self.data
        for i, key, value in ((0, "release_commit", "a"*40), (1, "extra_cli_checks", 150),
                              (2, "live_snapshot_vintage", "2026-12-04"), (3, "release_mp4_faststart", False),
                              (4, "before_png_sha256", "d"*64), (5, "wheel_bytes", 89178),
                              (6, "benchmark_summary", "182 ms"), (7, "injected", 1)):
            with self.subTest(key=key):
                record = data["projects"][i].copy()
                data["projects"][i][key] = value
                self.reject(data)
                data["projects"][i] = record

    def test_missing_keys(self):
        for key in self.data["projects"][0]:
            with self.subTest(key=key):
                clone = json.loads(json.dumps(self.data))
                del clone["projects"][0][key]
                self.reject(clone)

    def test_diagram_digest(self):
        record = self.data["projects"][0]
        file = self.site / "assets/diagrams/reconciliation-engine-architecture.svg"
        source = file.read_bytes()
        file.write_bytes(source.replace(b"CSV", b"TSV", 1))
        self.assertEqual(file.stat().st_size, record["architecture_svg_bytes"])
        with self.assertRaisesRegex(ValueError, "digest"):
            diagram_bytes(self.site, record)

    def test_diagram_size(self):
        record = self.data["projects"][1]
        file = self.site / "assets/diagrams/invoice-extraction-pipeline-architecture.svg"
        file.write_bytes(file.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "size"):
            diagram_bytes(self.site, record)

    def test_version_policy(self):
        for idx, record in enumerate(self.data["projects"]):
            wrong = "v1.0.0" if record["order"] in (6, 8) else "v1.0.1"
            with self.subTest(slug=record["slug"], wrong=wrong):
                clone = json.loads(json.dumps(self.data))
                clone["projects"][idx]["version"] = wrong
                self.file.write_text(json.dumps(clone), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "tier/version mismatch"):
                    load_registry(self.root)
