"""Static SVG safety and exact, conservative boxes for the generated art subset."""

from fractions import Fraction
from itertools import combinations
import re
from typing import NamedTuple
from xml.etree import ElementTree as ET


NS = "{http://www.w3.org/2000/svg}"
TAGS = set("svg title desc defs marker path rect g text style line polygon circle".split())
ATTRS = set("""
    aria-labelledby class d data-from data-node data-to fill font-family font-size font-weight
    height id marker-end markerHeight markerUnits markerWidth orient points refX refY role rx
    stroke stroke-dasharray stroke-linecap stroke-linejoin stroke-width text-anchor viewBox
    width x x1 x2 y y1 y2 cx cy r
""".split())


def parse_safe(source):
    raw = source.decode("utf-8")
    if "<!" in raw or "<?" in raw or raw.count("xmlns") != 1:
        raise ValueError("SVG declaration or namespace")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        raise ValueError("malformed SVG") from exc
    if root.tag != NS + "svg":
        raise ValueError("expected SVG root")

    ids, refs = set(), set()
    for node in root.iter():
        if not node.tag.startswith(NS) or node.tag[len(NS):] not in TAGS or node.attrib.keys() - ATTRS:
            raise ValueError(f"unsupported SVG tag or attributes on {node.tag}")
        if "id" in node.attrib:
            if node.get("id") in ids:
                raise ValueError("duplicate SVG ID")
            ids.add(node.get("id"))
        # Allow only local marker references after XML character decoding.
        for value in [node.text or "", node.tail or "", *node.attrib.values()]:
            refs.update(re.findall(r"url\(#([\w-]+)\)", value))
            plain = re.sub(r"url\(#[\w-]+\)", "", value)
            if re.search(r"//|\\|@|/\*|url\s*\(|(?:https?|javascript|data|file|sidecar):",
                         plain, re.I):
                raise ValueError("unsafe SVG resource")
    if refs - ids:
        raise ValueError("unresolved SVG reference")
    return root


def svg_size(source):
    """Read the outer SVG viewport, ignoring any nested marker viewBox."""
    viewbox = parse_safe(source).get("viewBox", "")
    match = re.fullmatch(r"0\s+0\s+([1-9][0-9]*)\s+([1-9][0-9]*)", viewbox)
    if not match:
        raise ValueError("expected a positive integer SVG viewBox at the origin")
    return tuple(map(int, match.groups()))


class Box(NamedTuple):
    left: Fraction
    top: Fraction
    right: Fraction
    bottom: Fraction

    def expand(self, pad):
        return Box(self.left - pad, self.top - pad, self.right + pad, self.bottom + pad)

    def margin(self, width, height):
        return min(self.left, self.top, width - self.right, height - self.bottom)

    def gap(self, other):
        # L-infinity separation is a lower bound on Euclidean distance.
        return max(other.left - self.right, self.left - other.right,
                   other.top - self.bottom, self.top - other.bottom, Fraction(0))


def number(value):
    if not re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?", value):
        raise ValueError("expected SVG coordinate in pixels")
    return Fraction(value)


def require_fields(node, fields):
    if len(node) or set(node.attrib) != set(fields.split()):
        raise ValueError(f"unsupported geometry in {node.tag}")
    for name in ("stroke", "fill"):
        if name in node.attrib and not re.fullmatch(r"#[0-9a-fA-F]{6}|none", node.get(name)):
            raise ValueError("unexpected paint")


def polygon_box(node):
    pairs = [tuple(map(number, point.split(","))) for point in node.get("points").split()]
    if len(pairs) < 3 or any(len(pair) != 2 for pair in pairs):
        raise ValueError("invalid polygon")
    xs, ys = zip(*pairs)
    return Box(min(xs), min(ys), max(xs), max(ys))


def obstacles(node):
    """Enclose filled shapes and the full stroke, including rounded caps and joins."""
    pad = number(node.get("stroke-width", "")) / 2
    if pad < 0:
        raise ValueError("negative stroke")
    tag = node.tag[len(NS):]
    if tag == "line":
        require_fields(node, "x1 y1 x2 y2 stroke stroke-width stroke-linecap")
        if node.get("stroke-linecap") != "round":
            raise ValueError("unsupported line cap")
        x1, y1, x2, y2 = map(number, map(node.get, ("x1", "y1", "x2", "y2")))
        shape = Box(min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
    elif tag == "polygon":
        require_fields(node, "points fill stroke stroke-width stroke-linejoin")
        if node.get("stroke-linejoin") != "round":
            raise ValueError("unsupported polygon join")
        shape = polygon_box(node)
    elif tag == "circle":
        require_fields(node, "cx cy r fill stroke stroke-width")
        x, y, r = map(number, map(node.get, ("cx", "cy", "r")))
        if r <= 0:
            raise ValueError("nonpositive circle radius")
        shape = Box(x - r, y - r, x + r, y + r)
    elif tag == "rect":
        require_fields(node, "x y width height rx fill stroke stroke-width")
        x, y, w, h, rx = map(number, map(node.get, ("x", "y", "width", "height", "rx")))
        if min(w, h) <= 0 or rx < 0:
            raise ValueError("invalid rectangle")
        shape = Box(x, y, x + w, y + h)
        if node.get("fill") == "none" and not rx:
            edges = (Box(x, y, x + w, y), Box(x, y + h, x + w, y + h),
                     Box(x, y, x, y + h), Box(x + w, y, x + w, y + h))
            return [edge.expand(pad) for edge in edges]
    else:
        raise ValueError(f"unsupported shape {tag}")
    return [shape.expand(pad)]


def label_box(node):
    require_fields(node, "x y text-anchor font-family font-size font-weight fill")
    text = node.text or ""
    if (node.get("text-anchor") != "middle" or node.get("font-family") != "monospace"
            or node.get("font-weight") != "bold" or node.get("fill") == "none"
            or not text.strip() or not text.isascii() or not text.isprintable()):
        raise ValueError("unsupported label metrics")
    x, y, em = map(number, map(node.get, ("x", "y", "font-size")))
    if em != 25:
        raise ValueError("unsupported label size")
    # One em per ASCII character plus 2 px of overhang on each side.
    radius = em * len(text) / 2 + 2
    return Box(x - radius, y - em * 6 / 5, x + radius, y + em * 2 / 5)


def verify_svg(source: bytes, kind: str) -> dict[str, Fraction]:
    root = parse_safe(source)
    if kind == "diagram":
        return {}
    if kind == "mark":
        if (root.attrib != {"viewBox": "0 0 96 96"} or len(root) != 3
                or root[0].tag != NS + "title" or len(root[0])):
            raise ValueError("invalid monogram")
        margins = []
        for node in root[1:]:
            if node.tag != NS + "polygon":
                raise ValueError("expected mark polygon")
            require_fields(node, "points fill")
            margins.append(polygon_box(node).margin(96, 96))
        if min(margins) < 8:
            raise ValueError("mark viewBox clearance below 8 px")
        return {"mark_viewbox": min(margins)}
    if kind != "poster" or root.attrib != {"viewBox": "0 0 960 600"}:
        raise ValueError("unsupported poster geometry")
    if (not len(root) or root[0].tag != NS + "rect" or root[0].get("stroke-width") != "0"
            or root[0].get("fill") == "none" or obstacles(root[0]) != [Box(0, 0, 960, 600)]):
        raise ValueError("invalid poster background")
    labels, shapes = [], []
    for node in root[1:]:
        if node.tag == NS + "text":
            labels.append(label_box(node))
        else:
            shapes.extend(obstacles(node))
    if len(labels) != 3 or not shapes:
        raise ValueError("expected artwork and three labels")
    text_viewbox = min(label.margin(960, 600) for label in labels)
    text_stroke = min(label.gap(shape) for label in labels for shape in shapes)
    text_text = min(a.gap(b) for a, b in combinations(labels, 2))
    if text_viewbox < 8:
        raise ValueError("text viewBox clearance below 8 px")
    if text_stroke < 8:
        raise ValueError("text to stroke clearance below 8 px")
    if text_text < 4:
        raise ValueError("text separation below 4 px")
    return {"text_viewbox": text_viewbox, "text_stroke": text_stroke, "text_text": text_text}
