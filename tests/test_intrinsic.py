"""Verify layout inputs on the ten real pages, separately from the build comparison."""
import struct

from support import SiteTest
from html_gate import Page, verify_html
from layout_gate import verify_layout
from svg_gate import svg_size


class IntrinsicTests(SiteTest):
    def reject(self, page, before, after, reason="intrinsic"):
        path = self.site / page
        source = path.read_text()
        self.assertIn(before, source)
        path.write_text(source.replace(before, after, 1))
        try:
            with self.assertRaisesRegex(ValueError, reason):
                verify_html(self.site)
        finally:
            path.write_text(source)

    def test_all_media(self):
        pages = verify_html(self.site)
        images = videos = 0
        for path in pages:
            page = Page(path)
            page.parse((self.site / path).read_text())
            images += sum(kind == "img" for _, kind, _ in page.assets)
            videos += sum(kind == "source" for _, kind, _ in page.assets)
        self.assertEqual((len(pages), images, videos), (10, 39, 8))

    def test_diagrams(self):
        for path in (self.site / "assets/diagrams").glob("*.svg"):
            with self.subTest(diagram=path.name):
                width, height = svg_size(path.read_bytes())
                page = f'case-studies/{path.name.removesuffix("-architecture.svg")}/index.html'
                before = f'{path.name}" width="{width}" height="{height}"'
                self.reject(page, before, f'{path.name}" height="{height}"')
                self.reject(page, before, f'{path.name}" width="{width}" height="{height + 1}"')

    def test_image_attributes(self):
        for attr in ("", 'width="0"', 'width="-96"', 'width="96.0"', 'width="36"', 'width="96px"'):
            with self.subTest(value=attr):
                self.reject("404.html", 'width="96"', attr)
        self.reject("index.html", 'height="600"', 'height="599"')
        self.reject("case-studies/executive-reporting-engine/index.html", 'height="1275"', "")

    def test_svg_root(self):
        file = self.site / "assets/diagrams/data-cleaner-scrambler-architecture.svg"
        source = file.read_text()
        self.assertEqual(svg_size(source.encode()), (1000, 864))
        for replacement in ("0 0 1000 863", "1 1 1000 864", "0 0 1000.5 864", "0 0 0 864"):
            file.write_text(source.replace("0 0 1000 864", replacement))
            with self.subTest(size=replacement), self.assertRaises(ValueError):
                verify_html(self.site)

    def test_png_ihdr(self):
        path = self.site / "assets/evidence/data-qa-harness/before.png"
        raw = bytearray(path.read_bytes())
        struct.pack_into(">I", raw, 16, 999)
        path.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "intrinsic"):
            verify_html(self.site)

    def test_video_avc1(self):
        path = self.site / "assets/media/webhook-sync-bridge/walkthrough-web.mp4"
        raw = bytearray(path.read_bytes())
        start = raw.index(b"avc1", raw.index(b"stsd")) + 4
        struct.pack_into(">HH", raw, start + 24, 1920, 1080)
        path.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "avc1 dimensions"):
            verify_html(self.site)

    def test_scroll_focus(self):
        page = "case-studies/data-qa-harness/index.html"
        self.reject(page, '<pre tabindex="0">', '<pre>', "keyboard scrolling")
        self.reject(page, '<code tabindex="0">', '<code tabindex="-1">', "keyboard scrolling")

    def test_shared_css(self):
        self.reject("404.html", '<link rel="stylesheet" href="/assets/style.css">', "", "shared stylesheet")
        self.reject("index.html", 'class="wrap"', 'class="wide"', "main wrapper")

    def test_image_box(self):
        path = self.site / "assets/style.css"
        path.write_text(path.read_text().replace("border: 0; padding: 0; box-shadow", "border: 0; padding: .6rem; box-shadow"))
        with self.assertRaisesRegex(ValueError, "padding"):
            verify_layout(self.site)
