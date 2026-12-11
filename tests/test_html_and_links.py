"""Exercise HTML policy independently of the generated-byte comparison."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from html_gate import Page, verify_html
from support import SiteTest


CASE = "case-studies/reconciliation-engine/index.html"
DOC = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Title</title></head><body><nav></nav><main>
<h1>Heading</h1><p>Words &amp; <strong>numbers</strong></p></main></body></html>"""


class HtmlTests(SiteTest):
    def insert(self, snippet, path="index.html", before="</main>"):
        file = self.site / path
        source = file.read_text(encoding="utf-8")
        self.assertEqual(source.count(before), 1)
        file.write_text(source.replace(before, snippet + before), encoding="utf-8")
        return source

    def reject(self, snippet, path="index.html", before="</main>"):
        original = self.insert(snippet, path, before)
        with self.assertRaises(ValueError):
            verify_html(self.site)
        (self.site / path).write_text(original, encoding="utf-8")

    def test_clean(self):
        pages = verify_html(self.site)
        self.assertEqual(len(pages), 10)
        self.assertIn("synthetic", pages[CASE].lower())

    def test_visible_text(self):
        self.assertEqual(Page("index.html").parse(DOC), "Heading Words & numbers")

    def test_relative_links_and_fragments(self):
        self.insert('<a href="case-studies/reconciliation-engine/#inside">Read</a>')
        self.insert('<p id="inside">Text</p><a href="#inside">Section</a>'
                    '<a href="../../">Back</a><img src="../../assets/mark.svg" width="96" height="96" alt="Mark">'
                    '<a href="../data-qa-harness/">Next</a>', CASE)
        verify_html(self.site)

    def test_missing_link(self):
        self.reject('<a href="/case-studies/absent/">Case</a>')

    def test_missing_fragment(self):
        self.reject('<a href="/case-studies/reconciliation-engine/#no-such-id">Case</a>')

    def test_local_fragment(self):
        self.reject('<a href="#absent">Local</a>')

    def test_missing_image(self):
        self.reject('<img src="/assets/missing.svg" width="96" height="96" alt="Missing">')

    def test_path_escape(self):
        for target in ("../index.html", "%2e%2e/index.html", r"\other.test\index.html"):
            with self.subTest(target=target):
                self.reject(f'<a href="{target}">Outside</a>')

    def test_script(self):
        self.reject("<ScRiPt>alert(1)</sCrIpT>")

    def test_external_asset(self):
        self.reject('<link rel="icon" href="https://github.com/veyrit/image">', before="</head>")
        self.reject('<img src="https://github.com/veyrit/image" width="96" height="96" alt="Outside">')

    def test_home_video(self):
        self.reject("<video></video>")

    def test_attributes(self):
        for snippet in (
            '<img src="/assets/mark.svg">',
            '<img src="/assets/mark.svg" alt=" ">',
            '<div id="same"></div><p id="same"></p>',
            '<p id="one" ID="two">Text</p>',
            '<p oNcLicK="alert(1)">Text</p>',
            '<img src="/assets/mark.svg" srcset="//outside.test/p" alt="Extra">',
            '<meta http-equiv="refresh" content="0">',
            '<p style="background:url(//outside.test)">Text</p>',
        ):
            with self.subTest(snippet=snippet):
                self.reject(snippet, before="</head>" if "<meta" in snippet else "</main>")

    def test_forbidden_elements(self):
        for snippet in ("<iframe></iframe>", "<object></object>", "<embed>", "<h1>Other</h1>"):
            with self.subTest(snippet=snippet):
                self.reject(snippet, CASE)

    def test_untrusted_links(self):
        for url in (
            "https://github.com/veyrit-other/project", "https://github.com/veyrit/../other",
            "https://veyrit.github.io/", "https://github.com@evil.test/veyrit/",
            "http://github.com/veyrit/example", "//outside.test", "file:///private",
            "sidecar://private", "jav&#x61;script:alert(1)", "java&#9;script:alert(1)",
            "data:text/plain,example",
        ):
            with self.subTest(url=url):
                self.reject(f'<a href="{url}">Outside</a>')

    def test_external_poster_and_link(self):
        self.reject('<video poster="//cdn.test/poster"></video>', CASE)
        self.reject('<link rel="stylesheet" href="http://outside.test/a">', before="</head>")

    def test_css(self):
        css = self.site / "assets/style.css"
        clean = css.read_text(encoding="utf-8")
        css.write_text(clean + 'p { background:url("mark.svg") }', encoding="utf-8")
        verify_html(self.site)
        for rule in (
            '@ImPoRt "outside.css"', "@im/**/port url(mark.svg)",
            "p { background: urL(//example.net/img) }", r'p { background: u\72l(/) }',
            'p { background: url("https://outside.test/") }', "p { background:url(gone) }",
        ):
            with self.subTest(rule=rule):
                css.write_text(clean + rule, encoding="utf-8")
                with self.assertRaises(ValueError):
                    verify_html(self.site)

    def test_required_markup(self):
        for token in ('<!doctype html>', 'lang="en"', '<meta charset="utf-8">',
                      'name="viewport"', 'Title', '<nav></nav>', '<h1>Heading</h1>'):
            with self.subTest(token=token), self.assertRaises(ValueError):
                Page("index.html").parse(DOC.replace(token, ""))
        with self.assertRaises(ValueError):
            Page("index.html").parse(DOC.replace("main>", "section>"))

    def test_unbalanced_markup(self):
        for snippet in ("<br></br>", "<div/>", "<b><i></b></i>", "<section>"):
            with self.subTest(snippet=snippet):
                self.reject(snippet)
