"""Test visible evidence independently from the byte equality check."""
from support import SiteTest
from docs_gate import DOCUMENTS, check_releases, verify_docs
from html_gate import verify_html
from registry import load_registry
from verify_site import U8_PAGE, U8_TERMINOLOGY_NOTE, check_copy, check_routes, screen, verify


BRIDGE_TERMS = (
    "configured ordering namespace", "comparable monotonic sequence numbers",
    "loopback peers", "127.0.0.1", "localhost", "::1", "privileged SQLite database rewrites",
    "external retention", "both hash-chain heads", "delivery policy", "head-of-line blocking",
    "unfinished", "dead-lettered predecessor", "operator replay settles it",
)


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

    def test_bridge_boundaries(self):
        for term in BRIDGE_TERMS:
            with self.subTest(term=term):
                self.missing(self.records[5], term)

    def test_bridge_claims(self):
        text = (self.root / "docs/CLAIMS.md").read_text()
        check_releases(text, self.records, False)
        for term in BRIDGE_TERMS:
            with self.subTest(term=term):
                self.assertIn(term, text)
                with self.assertRaisesRegex(ValueError, "webhook-sync-bridge missing"):
                    check_releases(text.replace(term, "omission"), self.records, False)

    def test_walkthrough_headings(self):
        for path in self.pages:
            if path.startswith("case-studies/"):
                with self.subTest(path=path):
                    html = (self.site / path).read_text()
                    self.assertEqual(html.count("<h2>Walkthrough</h2>"), 1)
                    self.assertEqual(html.count("<h3>Workflow summary</h3>"), 1)
                    self.assertLess(html.index("<h2>Walkthrough</h2>"), html.index("<video "))
                    self.assertLess(html.index("</video>"), html.index("<h3>Workflow summary</h3>"))

    def test_u8_note_verbatim(self):
        expected = (
            "Terminology correction: The original recording says “nearest-rank quantiles.” "
            "The released algorithm uses lower order-statistic selection at zero-based index "
            "(q * (n - 1)) // 100. The on-screen label is inaccurate; this clarification does "
            "not change the algorithm or its recorded outputs."
        )
        self.assertEqual(U8_TERMINOLOGY_NOTE, expected)
        html = (self.site / U8_PAGE).read_text()
        self.assertEqual(html.count(expected), 1)
        self.assertIn(f"30 fps</p>\n<p>{expected}</p>\n<h3>Workflow summary</h3>", html)

    def test_u8_note_required(self):
        text = self.pages[U8_PAGE]
        for replacement in ("", "A corrected label.", U8_TERMINOLOGY_NOTE.replace("inaccurate", "accurate")):
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                edited = text.replace(U8_TERMINOLOGY_NOTE, replacement)
                check_copy(self.records, self.pages | {U8_PAGE: edited})

    def test_u8_note_in_walkthrough_only(self):
        without = self.pages[U8_PAGE].replace(U8_TERMINOLOGY_NOTE, "")
        for moved in (U8_TERMINOLOGY_NOTE + " " + without, without + " " + U8_TERMINOLOGY_NOTE):
            with self.subTest(moved=moved[:30]), self.assertRaisesRegex(ValueError, "Terminology correction"):
                check_copy(self.records, self.pages | {U8_PAGE: moved})

    def test_u8_single_note(self):
        for extra in (U8_TERMINOLOGY_NOTE, "nearest-rank", "Nearest‑Rank"):
            with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, "prohibited copy"):
                check_copy(self.records, self.pages | {U8_PAGE: self.pages[U8_PAGE] + " " + extra})

    def test_u8_raw(self):
        path = self.site / U8_PAGE
        html = path.read_text()
        # An attribute is absent from the extracted page text.
        for extra in ("nearest&#45;rank", U8_TERMINOLOGY_NOTE):
            with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, "prohibited copy"):
                path.write_text(html.replace("<main ", f'<main title="{extra}" ', 1))
                verify(self.root)

    def test_u8_other_pages(self):
        for path, text in self.pages.items():
            if path != U8_PAGE:
                with self.subTest(path=path), self.assertRaisesRegex(ValueError, "prohibited copy"):
                    check_copy(self.records, self.pages | {path: text + " " + U8_TERMINOLOGY_NOTE})

    def test_u8_no_general_exemption(self):
        with self.assertRaisesRegex(ValueError, "prohibited copy"):
            screen(U8_TERMINOLOGY_NOTE, U8_PAGE)
        self.records[7]["extra"] = U8_TERMINOLOGY_NOTE
        with self.assertRaisesRegex(ValueError, "prohibited copy in registry"):
            check_copy(self.records, self.pages)

    def test_prohibited_document_claims(self):
        digest = verify(self.root)["site_sha256"]
        for name in DOCUMENTS:
            path = self.root / name
            original = path.read_text()
            for phrase in (U8_TERMINOLOGY_NOTE, "forcing full-file downloads",
                           "26 synthetic sample artifacts (plus another preview)"):
                with self.subTest(name=name, phrase=phrase), self.assertRaisesRegex(ValueError, "prohibited copy"):
                    path.write_text(original + "\n" + phrase)
                    verify_docs(self.root, self.records, digest)
            path.write_text(original)
