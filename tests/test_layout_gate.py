"""Exercise CSS changes in disposable site copies without a browser."""
from decimal import Decimal
from pathlib import Path
import tempfile
import unittest

from support import ROOT
from layout_gate import contrast, verify_layout


class LayoutTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir="/tmp")
        self.addCleanup(temp.cleanup)
        self.site = Path(temp.name)
        self.file = self.site / "assets/style.css"
        self.file.parent.mkdir()
        self.original = (ROOT / "site/assets/style.css").read_text(encoding="utf-8")

    def check(self, css):
        self.file.write_text(css, encoding="utf-8")
        return verify_layout(self.site)

    def reject(self, old, new, reason="."):
        self.assertIn(old, self.original)
        with self.assertRaisesRegex(ValueError, reason):
            self.check(self.original.replace(old, new, 1))

    def test_viewports(self):
        result = self.check(self.original)
        self.assertEqual(result["viewports_verified"], ["390x844", "1440x900", "1920x1200"])
        self.assertEqual(result["wrap_widths_px"], {"390x844": "3549/10", "1440x900": "1152", "1920x1200": "1152"})
        self.assertEqual(result["min_contrast_ratio"], "5.745")
        self.assertEqual(result["min_focus_ratio"], "6.235")

    def test_wrapper_overflow(self):
        for invalid in ("100%", "100.000001%", "125%"):
            with self.subTest(invalid=invalid):
                self.reject("91%", invalid, "wrapper overflow at 390px")

    def test_mobile_columns(self):
        self.reject(".grid, .evidence { grid-template-columns: minmax(0, 1fr); }", "", "expected 1 grid tracks at 390px")
        self.reject(".metrics { grid-template-columns: repeat(2", ".metrics { grid-template-columns: repeat(4",
                    "expected 2 grid tracks at 390px")

    def test_desktop_columns(self):
        self.reject("repeat(4, minmax(0, 1fr))", "repeat(3, minmax(0, 1fr))", "at 1440px")
        self.reject(".evidence { display: grid; grid-template-columns: repeat(2",
                    ".evidence { display: grid; grid-template-columns: repeat(1", "at 1440px")
        self.reject("minmax(0, 1fr)", "1fr", "unsupported grid")

    def test_media_blocks(self):
        self.reject("48rem", "18rem", "breakpoint")
        self.reject("@media (max-width: 48rem)", "@media screen")
        self.reject("@media print", "@media (min-width: 1px)")
        self.reject("overflow-wrap: anywhere;", "/* overflow-wrap: anywhere; */")

    def test_oversized_gap_and_padding(self):
        self.reject("gap: 2rem 1.6rem", "gap: 2rem 90rem", "usable track")
        self.reject("clamp(1rem, 5vw, 4rem)", "clamp(15rem, 5vw, 16rem)", "usable track")
        self.reject("clamp(1.1rem, 3vw, 2.2rem)", "clamp(12rem, 3vw, 13rem)", "usable track")

    def test_horizontal_scroll(self):
        self.reject("overflow-x: auto;", "", "overflow-x")
        self.reject("overflow-x: auto;", "overflow-x: auto; overflow: hidden;", "overflow-x")
        self.reject("pre, code, .table-scroll", "pre, .table-scroll", "max-width")

    def test_fit_controls(self):
        for old, new in (("overflow-wrap: anywhere", "overflow-wrap: normal"),
                         ("flex-wrap: wrap", "flex-wrap: nowrap"),
                         ("min-width: 0", "min-width: auto"),
                         (".evidence figure { min-width: 0", ".evidence figure { min-width: 800px"),
                         ("box-sizing: border-box", "box-sizing: content-box")):
            with self.subTest(old=old):
                self.reject(old, new)

    def test_media_sizing(self):
        for old, new in (("img { max-width: 100%", "img { max-width: 130%"),
                         ("figure img { width: 100%", "figure img { width: 200%"),
                         ("aspect-ratio: 16 / 10", "aspect-ratio: 16 / 9"),
                         ("aspect-ratio: 4 / 3", "aspect-ratio: 1 / 2"),
                         (".walkthrough { width: 100%", ".walkthrough { width: 1920px")):
            with self.subTest(old=old):
                self.reject(old, new)

    def test_unmodelled_overrides(self):
        for rule in ("body .grid { grid-template-columns: 90rem; }", ".wrap { min-width: 900px; }",
                     ".study .walkthrough { width: 90rem; }", "p { white-space: nowrap; }",
                     ".digest code { overflow-x: visible; }", ".card { opacity: .2; }"):
            with self.subTest(rule=rule):
                self.reject("@media print", rule + "\n@media print")

    def test_text_contrast(self):
        for color in ("#102e38", "#0f685a", "#496068", "#e2f2eb", "#ffffff", "#f6f6f0"):
            with self.subTest(color=color):
                self.reject(color, "#999999", "WCAG contrast below 4.5")
        self.reject("background: var(--accent); color: white",
                    "background: var(--accent); color: var(--ink)", "WCAG contrast below 4.5")

    def test_focus_contrast(self):
        self.reject("#8e4104", "#afafaf", "WCAG contrast below 3.0")
        self.reject("outline: 3px solid #8e4104;", "outline: none;")
        self.reject("outline-offset: 4px", "outline-offset: -4px")

    def test_contrast_thresholds(self):
        self.assertEqual(contrast({("#000000", "#ffffff")}, Decimal("4.5")), "21.000")
        self.assertEqual(contrast({("#767676", "#ffffff")}, Decimal("4.5")), "4.542")
        with self.assertRaises(ValueError):
            contrast({("#777777", "#ffffff")}, Decimal("4.5"))

    def test_print(self):
        self.reject(".walkthrough, .study .links", ".study .links")
        self.reject("header, footer, .skip", "header, .skip")
        self.reject("white-space: pre-wrap", "white-space: pre")
        self.reject("pre-wrap; overflow: visible", "pre-wrap; overflow: hidden")
        self.reject("background: white; color: black", "background: white; color: white")
