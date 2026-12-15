"""Test visible evidence independently from the byte equality check."""
from support import SiteTest
from docs_gate import DOCUMENTS, check_releases, verify_docs
from html_gate import verify_html
from registry import load_registry
from verify_site import U6_PAGE, U8_PAGE, check_copy, check_outputs, check_routes, screen, verify


OBSOLETE_U8_NOTE = (
    "Terminology correction: The original recording says “nearest-rank quantiles.” "
    "The released algorithm uses lower order-statistic selection at zero-based index "
    "(q * (n - 1)) // 100. The on-screen label is inaccurate; this clarification does "
    "not change the algorithm or its recorded outputs."
)
BRIDGE_TERMS = (
    "configured ordering namespace", "comparable monotonic sequence numbers",
    "literal IPv4 loopback address", "http://127.0.0.1:<port>/<path>",
    "explicit port", "permitted path", "privileged SQLite database rewrites",
    "external retention of both hash-chain heads.",
    "Keep the delivery policy to check historical lease and retry schedules.",
    "head-of-line blocking", "unfinished", "dead-lettered predecessor",
    "operator replay settles it",
)
PROHIBITED_U6_ALTERNATIVES = (
    " Also accepts localhost.",
    " Also accepts ::1.",
    " Also accepts IPv6 loopback.",
    " Also accepts 127.0.0.2.",
    " Requires external retention of both hash-chain heads and the delivery policy.",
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
            "Huawei Step 67", "PER_LINE_HALF_UP", "headline KPIs", "60/10s",
            "derived entity offset", "Idempotency-Key", r"\UXXXXXXXX", "(q * (n - 1)) // 100"
        ), strict=True):
            with self.subTest(term=term):
                self.missing(record, term)
        self.missing(self.records[0], "1,048,575")
        self.missing(self.records[0], "without flushing OS caches")
        self.missing(self.records[6], r"\uXXXX")
        self.missing(self.records[7], "10 lower order-statistic quantiles")

    def test_f4_host_revision_pairs(self):
        key = "case-studies/zero-trust-mcp/index.html"
        huawei = "84fce25ca552a6819f903c706b06a3d26376b3c0"
        lenovo = "b665e66a6ab45865fe00ea2b65d6536d759bdb3b"
        swapped_summary = (
            self.records[3]["benchmark_summary"]
            .replace(huawei, "__SWAP__")
            .replace(lenovo, huawei)
            .replace("__SWAP__", lenovo)
        )
        swapped_page = self.pages[key].replace(self.records[3]["benchmark_summary"], swapped_summary)
        records = [dict(r) for r in self.records]
        records[3]["benchmark_summary"] = swapped_summary
        with self.assertRaisesRegex(ValueError, "zero-trust-mcp missing"):
            check_copy(records, self.pages | {key: swapped_page})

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

    def test_bridge_rejects_appended_loopback_alternatives(self):
        for extra in PROHIBITED_U6_ALTERNATIVES:
            with self.subTest(surface="text", extra=extra):
                with self.assertRaisesRegex(ValueError, "prohibited U6"):
                    check_copy(self.records, self.pages | {U6_PAGE: self.pages[U6_PAGE] + extra})
        path = self.site / U6_PAGE
        original = path.read_text()
        try:
            for attr in ("localhost", "::1", "IPv6", "127.0.0.2", "both hash-chain heads and the delivery policy"):
                with self.subTest(surface="raw_attr", attr=attr):
                    path.write_text(original.replace("<main ", f'<main title="{attr}" ', 1))
                    with self.assertRaisesRegex(ValueError, "prohibited U6"):
                        verify(self.root)
        finally:
            path.write_text(original)

    def test_bridge_claims_reject_alternatives(self):
        text = (self.root / "docs/CLAIMS.md").read_text()
        anchor = "until recovery\nor operator replay settles it."
        self.assertIn(anchor, text)
        for extra in PROHIBITED_U6_ALTERNATIVES:
            with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, "prohibited U6"):
                check_releases(text.replace(anchor, anchor + extra, 1), self.records, False)

    def test_walkthrough_headings(self):
        for path in self.pages:
            if path.startswith("case-studies/"):
                with self.subTest(path=path):
                    html = (self.site / path).read_text()
                    self.assertEqual(html.count("<h2>Walkthrough</h2>"), 1)
                    self.assertEqual(html.count("<h3>Workflow summary</h3>"), 1)
                    self.assertLess(html.index("<h2>Walkthrough</h2>"), html.index("<video "))
                    self.assertLess(html.index("</video>"), html.index("<h3>Workflow summary</h3>"))

    def test_u8_walkthrough_links_and_provenance(self):
        path = self.site / U8_PAGE
        html = path.read_text()
        self.assertNotIn("Terminology correction", html)
        self.assertIn("30 fps</p>\n<h3>Workflow summary</h3>", html)
        self.assertIn("Lossless faststart remux with the original video and audio streams.", html)
        self.assertIn("409eecf0a6030910da85d9a31f38f3318fa46bbc", html)
        for old, new in (
            ("/releases/download/v1.0.1/data-qa-harness-walkthrough.mp4",
             "/releases/download/v1.0.0/data-qa-harness-walkthrough.mp4"),
            ("/releases/tag/v1.0.1", "/releases/tag/v1.0.0"),
            ("/tree/4a26ec50b72dacf31a799c2ee529694751ac28e0",
             "/tree/409eecf0a6030910da85d9a31f38f3318fa46bbc"),
            ("--branch v1.0.1 --depth 1", "--branch v1.0.0 --depth 1"),
        ):
            with self.subTest(link=new):
                self.assertIn(old, html)
                path.write_text(html.replace(old, new, 1))
                try:
                    with self.assertRaises(ValueError):
                        check_routes(self.site, self.records)
                finally:
                    path.write_text(html)
        remux = "Lossless faststart remux with the original video and audio streams."
        transcode = "H.264 High yuv420p web transcode with faststart and the original audio stream."
        for bad in (self.pages[U8_PAGE].replace(remux, transcode),
                    self.pages[U8_PAGE].replace(remux, remux + " " + transcode)):
            with self.subTest(provenance=bad[:40]), self.assertRaises(ValueError):
                check_outputs(self.root, self.records, self.pages | {U8_PAGE: bad})

    def test_u8_stale_terminology_and_notes_rejected(self):
        stale_note_without_nearest = (
            "Terminology correction: The original recording says lower quantiles."
        )
        for extra in (OBSOLETE_U8_NOTE, stale_note_without_nearest, "nearest-rank", "Nearest‑Rank"):
            with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, "prohibited copy"):
                check_copy(self.records, self.pages | {U8_PAGE: self.pages[U8_PAGE] + " " + extra})

    def test_u8_raw(self):
        path = self.site / U8_PAGE
        html = path.read_text()
        # An attribute is absent from the extracted page text.
        try:
            for extra in ("nearest&#45;rank", OBSOLETE_U8_NOTE,
                          "Terminology correction: The original recording"):
                with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, "prohibited copy"):
                    path.write_text(html.replace("<main ", f'<main title="{extra}" ', 1))
                    verify(self.root)
        finally:
            path.write_text(html)

    def test_u8_other_pages(self):
        for path, text in self.pages.items():
            if path != U8_PAGE:
                with self.subTest(path=path), self.assertRaisesRegex(ValueError, "prohibited copy"):
                    check_copy(self.records, self.pages | {path: text + " " + OBSOLETE_U8_NOTE})

    def test_u8_no_general_exemption(self):
        with self.assertRaisesRegex(ValueError, "prohibited copy"):
            screen(OBSOLETE_U8_NOTE, U8_PAGE)
        self.records[7]["extra"] = OBSOLETE_U8_NOTE
        with self.assertRaisesRegex(ValueError, "prohibited copy in registry"):
            check_copy(self.records, self.pages)

    def test_prohibited_document_claims(self):
        digest = verify(self.root)["site_sha256"]
        for name in DOCUMENTS:
            path = self.root / name
            original = path.read_text()
            for phrase in (OBSOLETE_U8_NOTE, "Terminology correction: The original recording",
                           "forcing full-file downloads",
                           "26 synthetic sample artifacts (plus another preview)"):
                with self.subTest(name=name, phrase=phrase), self.assertRaisesRegex(ValueError, "prohibited copy"):
                    path.write_text(original + "\n" + phrase)
                    verify_docs(self.root, self.records, digest)
            path.write_text(original)
