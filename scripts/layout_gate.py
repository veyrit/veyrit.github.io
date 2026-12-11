"""Check the published stylesheet's small, ordered CSS subset offline.

The width model assumes a 16 px default rem. It verifies the rules shared by
the ten pages, alongside html_gate's checks of their media and scroll regions.
"""
from decimal import Decimal, ROUND_DOWN, localcontext
from fractions import Fraction
from pathlib import Path
import re

VIEWPORTS = ((390, 844), (1440, 900), (1920, 1200))
REM = 16
NUMBER = r"(?:\d+(?:\.\d+)?|\.\d+)"


def rules(block):
    """Collect selector lists in source order. Reject unsupported width overrides."""
    result = {}
    while block.strip():
        match = re.match(r"\s*([^{}]+)\{([^{}]*)\}", block)
        if not match:
            raise ValueError("invalid CSS rule")
        selectors, declarations = match.groups()
        block = block[match.end():]
        for name in selectors.split(","):
            selector = " ".join(name.split())
            if not re.fullmatch(r"[a-z:.*][a-z0-9.:* +()-]*", selector):
                raise ValueError("unsupported CSS selector")
            props = result.setdefault(selector, {})
            for item in declarations.strip().removesuffix(";").split(";"):
                key, _, value = item.partition(":")
                key, value = key.strip(), " ".join(value.split())
                if not re.fullmatch(r"[a-z-]+", key) or not value or "!" in value:
                    raise ValueError("unsupported CSS declaration")
                if key.startswith("--") and selector != ":root":
                    raise ValueError("scoped variables are unsupported")
                if key == "overflow":
                    props["overflow-x"] = value
                props[key] = value
    return result


def parse_css(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    match = re.fullmatch(
        rf"([^@]*)@media\s*\(max-width:\s*({NUMBER})rem\)\s*\{{([^@]*)\}}\s*"
        r"@media\s+print\s*\{([^@]*)\}\s*", css)
    if not match or "\\" in css:
        raise ValueError("expected screen rules followed by mobile and print blocks")
    screen, breakpoint_rem, mobile, printing = match.groups()
    breakpoint = Fraction(breakpoint_rem) * REM
    if breakpoint != 768:
        raise ValueError("wrong mobile breakpoint")
    return rules(screen), breakpoint, rules(mobile), rules(printing)


def require(style, names, **fields):
    for selector in names:
        for field, expected in fields.items():
            prop = field.replace("_", "-")
            if style.get(selector, {}).get(prop) != expected:
                raise ValueError(f"expected {selector} {prop} = {expected}")


# These are the only selectors with sizing and overflow declarations in the
# shared stylesheet. An override such as .study .walkthrough must be reviewed
# before the same width arithmetic can apply.
SIZING = {
    "width": {".wrap", ".wordmark img", "nav", ".poster", "figure img", ".walkthrough", "table"},
    "max-width": {"p", ".lead", ".study", "img", "pre", "code", ".table-scroll"},
    "min-width": {".card", ".info", ".evidence figure", "table"},
    "grid-template-columns": {".grid", ".metrics", ".evidence"},
    "white-space": {"pre", "code"},
    "overflow-x": {"pre", "code", ".table-scroll", "pre code"},
    "overflow-wrap": {"body", "table"},
    "box-sizing": {"*"},
    "aspect-ratio": {".poster", ".walkthrough", ".evidence img"},
    "outline": {":focus-visible"},
    "outline-offset": {":focus-visible"},
}


def check_screen(style):
    require(style, ("*",), box_sizing="border-box")
    require(style, (":root",), font="100%/1.6 system-ui, sans-serif")
    require(style, ("body",), margin="0", overflow_wrap="anywhere")
    require(style, (".wrap",), margin_inline="auto")
    require(style, (".bar", "nav", ".wordmark", ".links", ".badges"), display="flex", flex_wrap="wrap")
    require(style, (".grid", ".evidence", ".metrics"), display="grid")
    require(style, (".card", ".info", ".evidence figure"), min_width="0")
    require(style, ("img",), max_width="100%", display="block")
    require(style, ("figure img", ".poster", ".walkthrough"), width="100%", height="auto")
    require(style, (".poster", ".walkthrough"), aspect_ratio="16 / 10")
    # Padding or borders on a replaced border-box can change its provisional
    # aspect ratio while a lazy image is still waiting to decode.
    require(style, ("figure img",), padding="0", border="0")
    require(style, (".evidence img",), aspect_ratio="4 / 3")
    require(style, (".walkthrough",), display="block")
    require(style, ("pre", "code"), white_space="pre")
    require(style, ("pre", "code", ".table-scroll"), max_width="100%", overflow_x="auto")
    require(style, ("table",), width="100%", min_width="36rem")
    require(style, (".wordmark img",), width="36px", height="auto")
    require(style, (":focus-visible",), outline_offset="4px")
    for selector, props in style.items():
        for key in props.keys() & SIZING.keys():
            if selector not in SIZING[key]:
                raise ValueError(f"unexpected {selector} override of {key}")
        if props.keys() & {"grid", "grid-template", "inline-size", "min-inline-size", "transform",
                           "column-gap", "grid-auto-columns", "background-color", "background-image", "opacity",
                           "outline-color", "outline-style", "outline-width", "text-wrap-mode", "all"}:
            raise ValueError("unsupported CSS override")
    if "width" in style["nav"]:
        require(style, ("nav",), width="100%")


def check_print(printing):
    require(printing, (".walkthrough", "header", "footer", ".skip"), display="none")
    require(printing, ("pre", "code", ".table-scroll"), white_space="pre-wrap",
            overflow="visible", overflow_x="visible")
    require(printing, (":root", ".action", "pre", ".digest code", "caption"), color="black", background="white")
    require(printing, ("table",), min_width="0", overflow_wrap="anywhere")


def lengths(value, pattern):
    match = re.fullmatch(pattern, re.sub(r"\s*,\s*", ",", value))
    if not match:
        raise ValueError(f"unsupported CSS measurement {value!r}")
    return tuple(Fraction(n) for n in match.groups())


def padding(value, width):
    minimum, percent, maximum = lengths(value, rf"clamp\(({NUMBER})rem,({NUMBER})vw,({NUMBER})rem\)")
    return max(minimum * REM, min(width * percent / 100, maximum * REM))


def columns(value):
    track = r"minmax\(0,1fr\)"
    value = re.sub(r"\s*,\s*", ",", value)
    if re.fullmatch(track, value):
        return 1
    match = re.fullmatch(rf"repeat\(([1-9]\d*),{track}\)", value)
    if not match:
        raise ValueError(f"unsupported grid tracks {value!r}")
    return int(match[1])


def check_width(style, width, mobile):
    limit, percentage = lengths(style[".wrap"].get("width", ""), rf"min\(({NUMBER})rem,({NUMBER})%\)")
    wrap = min(limit * REM, width * percentage / 100)
    if not 0 < wrap < width:
        raise ValueError(f"wrapper overflow at {width}px")
    study = style.get(".study", {})
    cap, = lengths(study.get("max-width", ""), rf"({NUMBER})rem")
    # Both the case study and each card have a 1 px border on either side.
    require(style, (".study", ".card"), border="1px solid var(--line)")
    require(style, (".info",), padding="var(--space)")
    inner = min(wrap, cap * REM) - 2 * (1 + padding(study.get("padding", ""), width))
    inset = 2 * (1 + padding(style[":root"].get("--space", ""), width))
    for selector, available, desktop in ((".grid", wrap, 2), (".evidence", inner, 2), (".metrics", wrap, 4)):
        rule = style[selector]
        count = columns(rule.get("grid-template-columns", ""))
        expected = desktop // 2 if mobile else desktop
        if count != expected:
            raise ValueError(f"{selector} expected {expected} grid tracks at {width}px")
        gap, = lengths(rule.get("gap", "0rem").split()[-1], rf"({NUMBER})rem")
        track = (available - (count - 1) * gap * REM) / count
        if track <= (inset if selector == ".grid" else 0):
            raise ValueError(f"{selector} has no usable track width at {width}px")
    return wrap


def luminance(color):
    """WCAG sRGB transfer function on opaque 8-bit channels."""
    def linear(channel):
        value = Decimal(channel) / 255
        if value <= Decimal("0.04045"):
            return value / Decimal("12.92")
        return ((value + Decimal("0.055")) / Decimal("1.055")) ** Decimal("2.4")

    rgb = bytes.fromhex(color[1:])
    return sum(Decimal(weight) * linear(channel)
               for weight, channel in zip(("0.2126", "0.7152", "0.0722"), rgb, strict=True))


def palette(style):
    """Test every normal ink on every light surface, plus inverse text and focus."""
    root = style.get(":root", {})

    def color(value):
        if value.startswith("var(") and value.endswith(")"):
            value = root.get(value[4:-1], "")
        value = {"black": "#000000", "white": "#ffffff"}.get(value, value)
        if not re.fullmatch("#[0-9a-fA-F]{6}", value):
            raise ValueError(f"unknown CSS color {value!r}")
        return value

    inks = {color(root.get(name, "")) for name in ("--ink", "--accent", "--muted")}
    surfaces = {color(root.get(name, "")) for name in ("--paper", "--card")} | {"#ffffff"}
    inverse = {"pre", "caption", ".action", ".action:hover"}
    pairs = set()
    require(style, (".walkthrough",), background="var(--card)")
    for name in inverse:
        props = style.get(name, {})
        pairs.add((color(props.get("color", "")), color(props.get("background", ""))))
    for selector in style.keys() - inverse:
        props = style[selector]
        if "color" in props:
            inks.add(color(props["color"]))
        if "background" in props:
            surfaces.add(color(props["background"]))
    pairs.update((ink, bg) for ink in inks for bg in surfaces)
    outline = style.get(":focus-visible", {}).get("outline", "")
    if not outline.startswith("3px solid "):
        raise ValueError("missing focus indicator")
    focus = color(outline.removeprefix("3px solid "))
    return pairs, {(focus, bg) for bg in surfaces}


def contrast(pairs, minimum):
    levels = {c: luminance(c) + Decimal("0.05") for c in set().union(*pairs)}
    worst = min(max(levels[a], levels[b]) / min(levels[a], levels[b]) for a, b in pairs)
    if worst < minimum:
        raise ValueError(f"WCAG contrast below {minimum}:1")
    # Report a lower bound. The pass/fail decision always uses the unrounded ratio.
    return str(worst.quantize(Decimal(".001"), rounding=ROUND_DOWN))


def verify_layout(site: Path):
    css = (site / "assets/style.css").read_text(encoding="utf-8")
    screen, breakpoint, mobile, printing = parse_css(css)
    check_print(printing)

    def overlay(extra):
        combined = {name: rule.copy() for name, rule in screen.items()}
        for name, props in extra.items():
            combined.setdefault(name, {}).update(props)
        return combined

    pairs, _ = palette(overlay(printing))
    focus_pairs = set()
    widths = {}
    for w, h in VIEWPORTS:
        small = w <= breakpoint
        style = overlay(mobile) if small else screen
        check_screen(style)
        widths[f"{w}x{h}"] = str(check_width(style, w, small))
        text, focus = palette(style)
        pairs.update(text)
        focus_pairs.update(focus)
    with localcontext() as ctx:
        ctx.prec = 36
        return {"viewports_verified": list(widths), "wrap_widths_px": widths,
                "min_contrast_ratio": contrast(pairs, Decimal("4.5")),
                "min_focus_ratio": contrast(focus_pairs, Decimal("3.0"))}
