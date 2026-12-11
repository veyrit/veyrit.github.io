"""Exercise the player, table and scroll rules apart from hash verification."""
from pathlib import Path
import shutil
import tempfile
import unittest

from support import ROOT
from html_gate import verify_html, verify_styles


CASE = "case-studies/reconciliation-engine/index.html"
MEDIA = "/assets/media/reconciliation-engine/walkthrough-web.mp4"
POSTER = "/assets/posters/reconciliation-engine-card.svg"
SOURCE = f'<source src="{MEDIA}" type="video/mp4">'
LINK = f'<a href="{MEDIA}">Download web-compatible MP4</a>'
PLAYER = (f'<video class="walkthrough" controls playsinline preload="none" width="1920" '
          f'height="1200" poster="{POSTER}">{SOURCE}{LINK}</video>')
TABLE = """<div class="table-scroll" tabindex="0">
<table><caption>Sample outcomes</caption>
<thead><tr><th scope="col">ID</th><th scope="col">Amount</th></tr></thead>
<tbody><tr><th scope="row">TX-101</th><td>$125.40</td></tr></tbody>
</table></div>"""
PAGE = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="stylesheet" href="/assets/style.css">
<title>Study</title></head><body><nav></nav><main class="wrap"><h1>Study</h1>
{PLAYER}
{TABLE}
<code tabindex="0">{"a" * 64}</code></main></body></html>"""


class PlayerTests(unittest.TestCase):
    def setUp(self):
        # Copy real fixtures so the player check includes avc1 and SVG dimensions.
        temp = tempfile.TemporaryDirectory(dir="/tmp")
        self.addCleanup(temp.cleanup)
        self.site = Path(temp.name) / "site"
        shutil.copytree(ROOT / "data", self.site.parent / "data")
        self.page = self.site / CASE
        self.page.parent.mkdir(parents=True)
        self.page.write_text(PAGE)
        for path in (MEDIA, POSTER, "/assets/style.css"):
            file = self.site / path.lstrip("/")
            file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / "site" / path[1:], file)

    def reject(self, before, after):
        self.assertIn(before, PAGE)
        self.page.write_text(PAGE.replace(before, after, 1))
        with self.assertRaises(ValueError):
            verify_html(self.site)

    def test_valid_player_and_table(self):
        visible = verify_html(self.site)[CASE]
        self.assertIn("TX-101 $125.40", visible)
        self.assertIn("Download web-compatible MP4", visible)

    def test_required_attributes(self):
        for field in ('controls', 'playsinline', 'preload="none"', 'width="1920"', 'height="1200"',
                      f'poster="{POSTER}"'):
            with self.subTest(field=field):
                self.reject(field, "")
        self.reject('preload="none"', 'preload="auto"')
        self.reject("controls", "controls autoplay")
        self.reject(POSTER, "/assets/posters/zero-trust-mcp-card.svg")

    def test_wrong_source(self):
        self.reject('type="video/mp4"', 'type="video/webm"')
        other = "/assets/media/zero-trust-mcp/walkthrough-web.mp4"
        file = self.site / other[1:]
        file.parent.mkdir()
        file.touch()
        self.reject(MEDIA, other)

    def test_video_children(self):
        for before, after in ((PLAYER, ""), (PLAYER, PLAYER * 2), (SOURCE, ""),
                              (SOURCE, SOURCE * 2), (LINK, ""), (LINK, '<a href="/">Wrong</a>'),
                              (SOURCE + LINK, LINK + SOURCE), (TABLE, SOURCE + TABLE)):
            with self.subTest(before=before, after=after):
                self.reject(before, after)

    def test_source_and_poster_must_resolve(self):
        for url in (MEDIA, POSTER):
            with self.subTest(url=url):
                file = self.site / url[1:]
                file.unlink()
                with self.assertRaisesRegex(ValueError, "missing target"):
                    verify_html(self.site)
                shutil.copyfile(ROOT / "site" / url[1:], file)

    def test_404_video(self):
        self.page.rename(self.site / "404.html")
        with self.assertRaisesRegex(ValueError, "404 video"):
            verify_html(self.site)

    def test_table_wrapper(self):
        self.reject('class="table-scroll"', 'class="table"')
        self.reject('tabindex="0"', '')

    def test_ragged_row(self):
        self.reject("<td>$125.40</td>", "")
        self.reject("</tbody>", '<tr><th scope="row">Extra</th><td>1</td><td>2</td></tr></tbody>')

    def test_table_structure(self):
        for before, after in ((TABLE, ""), ("<caption>Sample outcomes</caption>", ""),
                              ("<tbody>", "<tbody>text"), ('scope="row"', 'scope="col"'),
                              ('scope="col"', ''), ("<td>", '<td colspan="2">'),
                              ("</table>", "<td>Misplaced</td></table>"),
                              ("</thead>", "</thead><thead></thead>"),
                              ("</tbody>", "</tbody><tbody></tbody>")):
            with self.subTest(before=before):
                self.reject(before, after)

    def test_digest_wrapper(self):
        self.reject('<code tabindex="0">', '<code>')

    def test_responsive_css(self):
        css = (ROOT / "scripts/style.css").read_text(encoding="utf-8")
        verify_styles(css)
        for old, new in (("overflow-x: auto", "overflow-x: hidden"),
                         (".table-scroll", ".unrelated"), (".walkthrough", ".unrelated")):
            with self.subTest(old=old), self.assertRaises(ValueError):
                verify_styles(css.replace(old, new))
