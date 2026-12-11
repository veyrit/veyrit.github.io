"""Check the SVG policy and exact subpixel boundaries independently of rebuilds."""

from fractions import Fraction
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from artwork import MARK, POSTERS, Plate
from support import SiteTest
from svg_gate import verify_svg


class GeometryTests(SiteTest):
    def check(self, svg, kind="poster"):
        path = self.site / "probe.svg"
        path.write_text(svg, encoding="utf-8")
        return verify_svg(path.read_bytes(), kind)

    def test_architecture(self):
        diagrams = list((self.site / "assets/diagrams").glob("*.svg"))
        self.assertEqual(len(diagrams), 8)
        for path in diagrams:
            with self.subTest(diagram=path.name):
                self.assertEqual(verify_svg(path.read_bytes(), "diagram"), {})

    def test_posters(self):
        self.assertEqual(len(POSTERS), 8)
        for poster in POSTERS:
            with self.subTest(poster=poster.__name__):
                metrics = self.check(poster())
                self.assertTrue(all(isinstance(value, Fraction) for value in metrics.values()))
                self.assertGreaterEqual(metrics["text_viewbox"], 8)
                self.assertGreaterEqual(metrics["text_stroke"], 8)
                self.assertGreaterEqual(metrics["text_text"], 4)

    def test_mark(self):
        self.assertEqual(self.check(MARK, "mark"), {"mark_viewbox": Fraction(10)})
        with self.assertRaisesRegex(ValueError, "clearance"):
            self.check(MARK.replace("10,16", "7.9,16"), "mark")

    def test_viewbox_threshold(self):
        # 25 px em + 4 px overhang -> 14.5 px radius, leaving 8 px on the left.
        svg = Plate("#ffffff").finish(("A", "B", "C"))
        edge = svg.replace('x="176"', 'x="22.5"')
        self.assertEqual(self.check(edge)["text_viewbox"], 8)
        with self.assertRaisesRegex(ValueError, "viewBox clearance"):
            self.check(edge.replace("22.5", "22.49"))

    def test_stroke_threshold(self):
        # Ten characters end at x=303. A 4 px round stroke at x=313 starts at 311.
        svg = Plate("#ffffff").finish(("0123456789", "B", "C"))
        self.assertEqual(self.check(svg)["text_stroke"], 8)
        with self.assertRaisesRegex(ValueError, "stroke clearance"):
            self.check(svg.replace('x1="313"', 'x1="312.5"'))

    def test_text_threshold(self):
        svg = Plate("#ffffff").finish(("A", "B", "C"))
        edge = svg.replace('x="480"', 'x="209"')
        self.assertEqual(self.check(edge)["text_text"], 4)
        with self.assertRaisesRegex(ValueError, "separation"):
            self.check(edge.replace('x="209"', 'x="208.5"'))

    def test_vertical_gap(self):
        plate = Plate("#ffffff")
        plate.line(170, 571, 180, 571, 4)
        edge = plate.finish(("A", "B", "C"))
        self.assertEqual(self.check(edge)["text_stroke"], 8)
        with self.assertRaisesRegex(ValueError, "stroke clearance"):
            self.check(edge.replace("571", "570.99"))

    def test_hollow_border(self):
        plate = Plate("#ffffff")
        plate.rect(140, 504, 72, 67, "none", 4)
        edge = plate.finish(("A", "B", "C"))
        self.assertEqual(self.check(edge)["text_stroke"], 8)
        with self.assertRaisesRegex(ValueError, "stroke clearance"):
            self.check(edge.replace('height="67"', 'height="66"'))

    def test_filled_obstacles(self):
        for kind in ("circle", "polygon", "rectangle"):
            with self.subTest(shape=kind):
                plate = Plate("#ffffff")
                if kind == "circle":
                    plate.circle(176, 551, 3)
                elif kind == "polygon":
                    plate.poly("175,540 177,561 179,555", "#ffffff")
                else:
                    plate.rect(160, 520, 33, 42)
                with self.assertRaisesRegex(ValueError, "stroke clearance"):
                    self.check(plate.finish(("A", "B", "C")))

    def test_reject_unmodeled_geometry(self):
        svg = Plate("#ffffff").finish(("A", "B", "C"))
        for before, after in (
            ("960 600", "600 960"), ("monospace", "serif"), ("middle", "end"),
            ('x="176"', 'x="176px"'), ('x="176"', 'x="176" transform="scale(2)"'),
            ("<text ", '<text stroke-width="8" '), (">A<", ">非常<"),
            ('stroke-width="4"', 'stroke-width="-4"'),
        ):
            self.assertIn(before, svg)
            with self.subTest(change=after), self.assertRaises(ValueError):
                self.check(svg.replace(before, after))

    def test_xml_safety(self):
        for snippet in (
            "<!--comment-->", "<?xml-stylesheet?>", "<script/>", "<foreignObject/>",
            '<image href="https://example.test/x"/>', '<rect onload="alert(1)"/>',
            '<rect fill="url(&#x2f;/example.test/img)"/>', '<rect fill="url(#missing)"/>',
            '<style>@import "x"</style>', '<style>x {fill:u\\72l(x)}</style>',
            '<title>https://example.test</title>', "<unclosed>",
        ):
            with self.subTest(snippet=snippet), self.assertRaises(ValueError):
                self.check(MARK.replace("</svg>", snippet + "</svg>"), "diagram")
