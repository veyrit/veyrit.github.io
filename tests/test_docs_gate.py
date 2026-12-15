"""Check independent release claims in disposable copies with no Git or network."""
from hashlib import sha256

from support import SiteTest
from docs_gate import DOCUMENTS, verify_docs
from registry import load_registry


class DocsTests(SiteTest):
    def setUp(self):
        super().setUp()
        self.projects = load_registry(self.root)
        digest = sha256()
        for path in sorted(p for p in self.site.rglob("*") if p.is_file()):
            digest.update(path.relative_to(self.site).as_posix().encode() + b"\0" + sha256(path.read_bytes()).digest())
        self.site_sha = digest.hexdigest()

    def verify(self):
        verify_docs(self.root, self.projects, self.site_sha)

    def reject(self, name, reason, before, after):
        path = self.root / name
        text = path.read_text()
        self.assertIn(before, text)
        altered = text.replace(before, after, 1) if before else text + "\n" + after
        self.assertNotEqual(text, altered)
        path.write_text(altered)
        try:
            with self.subTest(document=name, value=after), self.assertRaisesRegex(ValueError, reason):
                self.verify()
        finally:
            path.write_text(text)

    def test_candidate(self):
        self.verify()

    def test_prohibited_copy(self):
        for name in DOCUMENTS:
            for phrase in ("ENTERPRISE-GRADE", "Deliver once", "nearest‑rank", "275,267 rows/s", "zero-**defect**"):
                self.reject(name, "prohibited copy", "", phrase)

    def test_unsafe_uri(self):
        for name in DOCUMENTS:
            for uri in ("file:///private", "SiDeCaR://host", "JavaScript&#58;example", "javascript%3Aexample"):
                self.reject(name, "unsafe URI", "", uri)

    def test_site_digest(self):
        for name in DOCUMENTS:
            self.reject(name, "site_sha256", self.site_sha, "f" * 64)

    def test_manifest_digests(self):
        for data in (self.root / "data").glob("*.json"):
            for name in DOCUMENTS:
                self.reject(name, "digest mismatch", sha256(data.read_bytes()).hexdigest(), "a" * 64)

    def test_releases(self):
        for name in DOCUMENTS:
            for project in self.projects:
                self.reject(name, "release inventory", project["release_commit"], "1" * 40)
            self.reject(name, "release inventory", "v1.0.1", "v1.0.0")
        self.reject("README.md", "release inventory",
                    "| `v1.0.1` | `4a26ec50b72dacf31a799c2ee529694751ac28e0` |",
                    "| `v1.0.0` | `4a26ec50b72dacf31a799c2ee529694751ac28e0` |")
        self.reject("docs/CLAIMS.md", "release inventory",
                    "`v1.0.1` · `4a26ec50b72dacf31a799c2ee529694751ac28e0`",
                    "`v1.0.0` · `4a26ec50b72dacf31a799c2ee529694751ac28e0`")
        self.reject("README.md", "release inventory", "403 / 169", "403 / 170")
        self.reject("docs/CLAIMS.md", "release inventory", "403 tests passed", "402 tests passed")

    def test_dependencies_and_vintage(self):
        for name in DOCUMENTS:
            self.reject(name, "missing", "Six packages", "Five packages")
            self.reject(name, "missing", "2026-12-03", "2026-12-04")
        self.reject("docs/CLAIMS.md", "pypdf", "pypdf==6.21.4", "pypdf==6.21.5")

    def test_claim_boundary(self):
        for term in ("atomically", "4 ms coarse-clock simulations", "archive bytes may vary",
                     r"\UXXXXXXXX", "http://127.0.0.1:<port>/<path>",
                     "Keep the delivery policy to check historical lease and retry schedules.",
                     "Huawei Step 67", "without flushing OS caches",
                     "409eecf0a6030910da85d9a31f38f3318fa46bbc",
                     "84fce25ca552a6819f903c706b06a3d26376b3c0"):
            self.reject("docs/CLAIMS.md", "missing", term, "omitted")

    def test_paths(self):
        for name in DOCUMENTS:
            for value in ("`scripts/absent.py`", "`missing/`", "[here](missing.md)",
                          "[reference]: nowhere.md", "[test](%2e%2e/escape)", "`/case-studies/no-such-page/`",
                          "`scripts/missing guide.md`", "`python3.13 -I -B scripts/absent.py`"):
                self.reject(name, "documentation path", "", value)

    def test_symlink(self):
        path = self.root / "docs/CLAIMS.md"
        path.rename(path.with_name("other.md"))
        path.symlink_to("other.md")
        with self.assertRaisesRegex(ValueError, "symlink|unsafe"):
            self.verify()
