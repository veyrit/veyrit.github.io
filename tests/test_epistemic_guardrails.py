"""Test visible evidence independently from the byte equality check."""
from support import SiteTest
from html_gate import verify_html
from registry import load_registry
from verify_site import check_copy, check_routes, screen


class CopyTests(SiteTest):
    def setUp(self):
        super().setUp()
        self.records = load_registry(self.root)
        self.pages = verify_html(self.site)

    def test_valid(self):
        check_copy(self.records, self.pages)
        check_routes(self.site, self.records)

    def test_hype(self):
        for phrase in ("ZERO-DEFECT", "bulletproof", "100% safe", "enterprise-grade", "nearest-rank",
                       "ten deciles", "2^53 - 1", "275,267 rows/s", "275267 rows/s", "deliver once",
                       "todo", "lorem ipsum", "coming soon", "live warehouse", "universal anonymization",
                       "Nearest‑Rank", "deliver\nonce", "2^53−1", "275,267 ROWS / S", "to\u200bdo",
                       "all eight repositories have zero third-party code"):
            with self.subTest(phrase=phrase), self.assertRaises(ValueError):
                screen(phrase, "test")

    def test_registry_copy(self):
        self.records[5]["extra"] = "Deliver ONCE"
        with self.assertRaisesRegex(ValueError, "prohibited copy in registry"):
            check_copy(self.records, self.pages)

    def test_split_html_claim(self):
        file = self.site / "404.html"
        file.write_text(file.read_text().replace("</main>", "<p>bullet<b>pr&#111;of</b></p></main>"))
        with self.assertRaisesRegex(ValueError, "prohibited copy"):
            check_copy(self.records, verify_html(self.site))

    def missing(self, record, word):
        key = f'case-studies/{record["slug"]}/index.html'
        text = self.pages[key]
        self.assertIn(word, text)
        edited = text.replace(word, "omission")
        with self.assertRaises(ValueError):
            check_copy(self.records, self.pages | {key: edited})

    def test_guardrails(self):
        for record, term in zip(self.records, (
            "1,048,575", "PER_LINE_HALF_UP", "headline KPIs", "60/10s",
            "derived entity offset", "Idempotency-Key", r"\uXXXX", "(q * (n - 1)) // 100"
        ), strict=True):
            with self.subTest(term=term):
                self.missing(record, term)

    def test_two_pass_scope(self):
        for record in self.records[6:]:
            for term in ("4 ms", "trusted-parent", "closed-inventory", "stable-input"):
                with self.subTest(project=record["slug"], term=term):
                    self.missing(record, term)

    def test_artifact_fields(self):
        for record in self.records:
            for key in ("wheel_sha256", "architecture_svg_sha256", "release_commit", "version",
                        "release_tree", "release_mp4_sha256", "benchmark_summary"):
                with self.subTest(project=record["slug"], field=key):
                    self.missing(record, record[key])
            self.missing(record, "Synthetic data")

    def test_commands_cannot_substitute_for_evidence(self):
        key = "case-studies/invoice-extraction-pipeline/index.html"
        text = self.pages[key].replace(self.records[1]["release_commit"], "omitted", 1)
        self.assertIn(self.records[1]["release_commit"], text)
        with self.assertRaisesRegex(ValueError, "missing release_commit"):
            check_copy(self.records, self.pages | {key: text})

    def test_spine(self):
        self.missing(self.records[2], "Architecture Diagram")
        self.missing(self.records[5], "Clean-Room Reproduction & GitHub Repository")

    def test_snapshot_route(self):
        path = self.site / "index.html"
        path.write_text(path.read_text().replace(self.records[2]["live_snapshot_url"], "/"))
        with self.assertRaises(ValueError):
            check_routes(self.site, self.records)

    def test_download_version(self):
        path = self.site / "case-studies/webhook-sync-bridge/index.html"
        path.write_text(path.read_text().replace("/download/v1.0.1/", "/download/v1.0.0/"))
        with self.assertRaises(ValueError):
            check_routes(self.site, self.records)

    def test_receiver_condition_stays_prominent(self):
        for key in ("index.html", "case-studies/webhook-sync-bridge/index.html"):
            with self.subTest(path=key):
                text = self.pages[key]
                condition = "target receiver to persist and honor Idempotency-Key atomically with the effect"
                self.assertIn(condition, text)
                edited = text.replace(condition, "target to accept retries")
                if key != "index.html":
                    edited = edited.replace("Operational limits", "Operational limits " + condition)
                with self.assertRaisesRegex(ValueError, "Idempotency-Key"):
                    check_copy(self.records, self.pages | {key: edited})
