"""Check the site's static HTML subset and resolve links without making requests."""

from html.parser import HTMLParser
from pathlib import Path
import re
from struct import unpack
from urllib.parse import unquote, urlsplit

from media_gate import media_path, verify_mp4
from registry import PINS, load_registry
from svg_gate import svg_size


VOID = set("area base br col embed hr img input link meta param source track wbr".split())
BLOCKED = set("script iframe object embed base style noscript template svg math".split())
HEAD = {"meta", "title", "link"}
BLOCK = set(
    "header footer main section nav article aside div p br hr li dt dd h1 h2 h3 h4 h5 h6 "
    "figure figcaption address blockquote pre caption th td tr details summary".split()
)
DANGEROUS = re.compile(r"(?:javascript|file|sidecar|vbscript|data):", re.I)
SNAPSHOT = "https://veyrit.github.io/ops-pipeline-dashboard/"


CASES = {f"case-studies/{slug}/index.html": slug for slug in PINS}
TABLE_CHILDREN = {"table": {"caption", "thead", "tbody"}, "thead": {"tr"},
                  "tbody": {"tr"}, "tr": {"th", "td"}}
TABLE_PARTS = set.union(*TABLE_CHILDREN.values()) | {"tfoot", "colgroup", "col"}


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.stack = []
        self.fields = []
        self.slug = CASES.get(path)
        self.media_url = f"/assets/media/{self.slug}/walkthrough-web.mp4"
        self.video_children = []
        self.tables = 0
        self.seen = set()
        self.ids = set()
        self.links = []
        self.assets = []
        self.title = []
        self.text = []

    def fail(self, reason):
        raise ValueError(f"{self.path}:{self.getpos()[0]} {reason}")

    def parse(self, source):
        self.feed(source)
        self.close()
        if self.stack:
            self.fail(f"unclosed {self.stack[-1]}")
        missing = {"doctype", "html", "head", "body", "charset", "viewport",
                   "title", "main", "nav", "h1"} - self.seen
        if missing:
            self.fail(f"missing {sorted(missing)}")
        if not "".join(self.title).strip():
            self.fail("empty title")
        return " ".join("".join(self.text).split())

    def once(self, item):
        if item in self.seen:
            self.fail(f"duplicate {item}")
        self.seen.add(item)

    def handle_decl(self, decl):
        if decl.lower() != "doctype html" or self.getpos() != (1, 0):
            self.fail("require <!doctype html> first")
        self.once("doctype")

    def handle_pi(self, data):
        self.fail("unexpected processing instruction")

    def unknown_decl(self, data):
        self.fail("unexpected declaration")

    def player(self, tag, parent, fields):
        if tag == "video" and self.path == "index.html":
            self.fail("homepage video")
        if tag == "video" and self.path == "404.html":
            self.fail("404 video")
        if tag == "video" and self.slug:
            self.once("video")
            required_player = {
                "class": "walkthrough", "controls": "", "playsinline": "", "preload": "none",
                "width": "1920", "height": "1200", "poster": f"/assets/posters/{self.slug}-card.svg",
            }
            if fields != required_player:
                self.fail("invalid video attributes")
        if tag == "source":
            if parent != "video":
                self.fail("misplaced source")
            if fields != {"src": self.media_url, "type": "video/mp4"}:
                self.fail("invalid video source")
        if parent == "video":
            self.video_children.append(tag)
            if tag == "a" and fields.get("href") != self.media_url:
                self.fail("invalid video fallback")

    def scrolling_table(self):
        return (self.stack[-1] == "div" and "table-scroll" in self.fields[-1].get("class", "").split()
                and self.fields[-1].get("tabindex") == "0")

    def table(self, tag, parent, fields):
        """Validate the generated, rectangular, single-header-row table subset."""
        if parent in TABLE_CHILDREN or tag in TABLE_PARTS:
            if tag not in TABLE_CHILDREN.get(parent, set()):
                self.fail(f"misplaced {tag} in {parent}")
        if tag == "table":
            if "table" in self.stack:
                self.fail("nested table")
            if not self.scrolling_table():
                self.fail("table needs a keyboard-accessible scroll wrapper")
            self.tables += 1
            self.parts = []
            self.columns = 0
            self.body_rows = 0
        elif parent == "table":
            self.parts.append(tag)
        elif tag == "tr":
            self.cells = 0
        elif parent == "tr":
            header = self.stack[-2] == "thead"
            scope = "col" if header else "row" if self.cells == 0 else None
            if tag != ("th" if scope else "td") or fields.get("scope") != scope:
                self.fail("wrong table cell or header scope")
            if "colspan" in fields or "rowspan" in fields:
                self.fail("spanning cells are unsupported")
            self.cells += 1

    def close_table_part(self, tag):
        if tag == "tr":
            if self.stack[-1] == "thead":
                if self.columns or self.cells < 2:
                    self.fail("expected one table header row with at least two columns")
                self.columns = self.cells
            else:
                if self.cells != self.columns:
                    self.fail("ragged table row")
                self.body_rows += 1
        elif tag == "table":
            if self.parts != ["caption", "thead", "tbody"] or not self.columns or not self.body_rows:
                self.fail("incomplete table")

    def handle_data(self, data):
        if self.stack and self.stack[-1] in TABLE_CHILDREN and data.strip():
            self.fail("unexpected text outside table cells")
        if re.search(r"[a-fA-F0-9]{64}", data):
            if not any(fields.get("tabindex") == "0" and (tag in {"code", "pre"} or
                       "table-scroll" in fields.get("class", "").split())
                       for tag, fields in zip(self.stack, self.fields)):
                self.fail("digest needs a keyboard-accessible scroll wrapper")
        if "title" in self.stack:
            self.title.append(data)
        elif "body" in self.stack:
            self.text.append(data)
        elif data.strip():
            self.fail("text outside body or title")

    def handle_starttag(self, tag, attrs):
        if tag in BLOCKED:
            self.fail(f"blocked <{tag}>")
        parent = self.stack[-1] if self.stack else None
        if tag in {"html", "head", "body", "title", "main", "h1"}:
            self.once(tag)
        if tag == "html":
            if parent or "doctype" not in self.seen:
                self.fail("invalid root")
        elif tag in {"head", "body"}:
            if parent != "html" or (tag == "body" and "head" not in self.seen):
                self.fail(f"misplaced {tag}")
        elif tag in HEAD:
            if parent != "head":
                self.fail(f"misplaced {tag}")
        elif "body" not in self.stack:
            self.fail(f"misplaced {tag}")
        if tag == "nav":
            self.seen.add(tag)
        if tag == "a" and "a" in self.stack:
            self.fail("nested anchor")
        if tag in BLOCK:
            self.text.append(" ")

        fields = {key: value or "" for key, value in attrs}
        if len(fields) != len(attrs):
            self.fail("duplicate attribute")
        self.player(tag, parent, fields)
        self.table(tag, parent, fields)
        if tag == "html" and fields.get("lang") != "en":
            self.fail("require lang=en")
        if tag == "meta":
            if "charset" in fields:
                self.once("charset")
                if fields["charset"].lower() != "utf-8":
                    self.fail("require UTF-8")
            if fields.get("name", "").lower() == "viewport":
                self.once("viewport")
                if not fields.get("content", "").strip():
                    self.fail("empty viewport")
        if tag == "link" and "stylesheet" in fields.get("rel", "").lower().split():
            self.once("stylesheet")
            if fields != {"rel": "stylesheet", "href": "/assets/style.css"}:
                self.fail("expected shared stylesheet")
        if tag == "main" and "wrap" in fields.get("class", "").split():
            self.seen.add("wrap")
        if tag == "img" and (not fields.get("alt", "").strip() or "src" not in fields):
            self.fail("require image src and alt")
        if tag in {"img", "source"}:
            box = fields if tag == "img" else self.fields[-1]
            self.assets.append((fields["src"], tag, (box.get("width"), box.get("height"))))
        if tag == "pre" or tag == "code" and "pre" not in self.stack:
            if fields.get("tabindex") != "0":
                self.fail(f"{tag} needs keyboard scrolling")
        if tag in {"a", "link"} and "href" not in fields:
            self.fail("missing href")
        if "id" in fields:
            value = fields["id"]
            if not value or value in self.ids or re.search(r"\s", value):
                self.fail("empty, invalid or duplicate ID")
            self.ids.add(value)

        for key, value in fields.items():
            if key.startswith("on") or key in {
                "style", "srcset", "imagesrcset", "srcdoc", "http-equiv", "ping", "hidden"
            }:
                self.fail(f"blocked attribute {key}")
            if DANGEROUS.search("".join(value.split())):
                self.fail("blocked URI")
            if key in {"href", "src", "poster", "action", "formaction"}:
                self.links.append((value, tag == "a" and key == "href"))
            elif re.search(r"(?:https?:)?//", value, re.I):
                self.fail(f"unexpected URL in {key}")
        if tag not in VOID:
            self.stack.append(tag)
            self.fields.append(fields)

    def handle_startendtag(self, tag, attrs):
        if tag not in VOID:
            self.fail(f"self-closing <{tag}>")
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if not self.stack or self.stack.pop() != tag:
            self.fail(f"unexpected </{tag}>")
        self.fields.pop()
        self.close_table_part(tag)
        if tag == "video" and self.slug and self.video_children != ["source", "a"]:
            self.fail("expected one video source followed by its fallback link")
        if tag in BLOCK:
            self.text.append(" ")


def resolve(source, url, anchor, files, ids):
    """Use the browser's public directory as base and never open a referenced path."""
    if not url or re.search(r"[\s\\\x00-\x1f\x7f]", url):
        raise ValueError(f"{source} invalid URL {url!r}")
    parts = urlsplit(url)
    if parts.scheme or url.startswith("//"):
        approved = (
            url == SNAPSHOT or url == "https://github.com/veyrit"
            or url.startswith("https://github.com/veyrit/")
        ) and ".." not in unquote(parts.path).split("/")
        if not anchor or not approved:
            raise ValueError(f"{source} external URL {url!r}")
        return

    path = unquote(parts.path, errors="strict")
    fragment = unquote(parts.fragment, errors="strict")
    target = source
    if path:
        names = [] if path.startswith("/") else source.split("/")[:-1]
        for name in path.split("/"):
            if name == "..":
                if not names:
                    raise ValueError(f"{source} link escapes site {url!r}")
                names.pop()
            elif name not in ("", "."):
                names.append(name)
        if path.endswith("/") or path.split("/")[-1] in {".", ".."}:
            names.append("index.html")
        target = "/".join(names)
    if target not in files:
        raise ValueError(f"{source} missing target {url!r}")
    if fragment and fragment not in ids.get(target, set()):
        raise ValueError(f"{source} missing fragment {url!r}")
    return target


def css_links(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    if re.search(r"\\|@import|@font-face|image-set\s*\(|https?:|//", css, re.I):
        raise ValueError("external or unsupported CSS resource")
    for start in re.finditer(r"\burl\s*\(", css, re.I):
        token = re.match(r"""\s*(?:"([^"]*)"|'([^']*)'|([^'"()\s]+))\s*\)""", css[start.end():])
        if not token:
            raise ValueError("invalid CSS url()")
        yield next(group for group in token.groups() if group is not None)


def verify_styles(css):
    """Check the shared screen rules used by players and keyboard-scrollable content."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"@media\s+print\s*\{(?:[^{}]|\{[^{}]*\})*\}", "", css)
    rules = {}
    for selectors, declarations in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        for selector in selectors.split(","):
            rule = rules.setdefault(selector.strip(), {})
            for item in declarations.split(";"):
                name, _, value = item.partition(":")
                rule[name.strip()] = "".join(value.split())
    for selector in ("pre", "code", ".table-scroll"):
        rule = rules.get(selector, {})
        if rule.get("overflow-x") != "auto" or rule.get("max-width") != "100%":
            raise ValueError(f"missing horizontal scrolling for {selector}")
    video = rules.get(".walkthrough", {})
    required = {"width": "100%", "height": "auto", "aspect-ratio": "16/10", "display": "block"}
    if not required.items() <= video.items():
        raise ValueError("missing responsive player styles")


def intrinsic_size(asset, tag, frames):
    if asset.suffix == ".mp4" and tag == "source":
        return verify_mp4(asset.read_bytes(), frames)
    if asset.suffix == ".svg" and tag == "img":
        return svg_size(asset.read_bytes())
    if asset.suffix == ".png" and tag == "img":
        with asset.open("rb") as stream:
            header = stream.read(24)
        if len(header) == 24 and header[:16] == b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR":
            width, height = unpack(">II", header[16:])
            if width and height:
                return width, height
    raise ValueError(f"invalid intrinsic image or video at {asset}")


def check_dimensions(site, assets, resolved):
    # Only read paths already checked by the link resolver. Compare decimal
    # strings so omitted, fractional, negative and unit-suffixed sizes fail.
    sizes = {}
    frames = {}
    for source, url, tag, declared in assets:
        target = resolved[source, url]
        if target is None:
            raise ValueError(f"{source} requires a local image or video")
        path = site / target
        if path.resolve() != site.resolve() / target:
            raise ValueError(f"unsafe asset at {target}")
        if tag == "source" and not frames:
            frames = {media_path(p["slug"]): p["release_mp4_frames"] for p in load_registry(site.parent)}
        if (target, tag) not in sizes:
            sizes[target, tag] = intrinsic_size(path, tag, frames.get(target))
        actual = sizes[target, tag]
        if declared != tuple(map(str, actual)):
            raise ValueError(f"{source} requires intrinsic width and height {actual} for {url}")


def verify_html(site: Path) -> dict[str, str]:
    files = {p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file()}
    texts, ids, links, assets = {}, {}, [], []
    for path in sorted(files):
        if path.endswith(".html"):
            if path not in CASES and path not in {"index.html", "404.html"}:
                raise ValueError(f"unexpected page {path}")
            page = Page(path)
            texts[path] = page.parse((site / path).read_text(encoding="utf-8"))
            if not {"stylesheet", "wrap"} <= page.seen:
                raise ValueError(f"{path} missing shared stylesheet or main wrapper")
            if page.slug and "video" not in page.seen:
                raise ValueError(f"{path} missing walkthrough")
            if page.slug and page.tables != 1:
                raise ValueError(f"{path} expected one preview table")
            ids[path] = page.ids
            assets.extend((path, *asset) for asset in page.assets)
            links.extend((path, value, anchor) for value, anchor in page.links)
        if path.endswith(".css"):
            css = (site / path).read_text(encoding="utf-8")
            verify_styles(css)
            links.extend((path, url, False) for url in css_links(css))
    resolved = {(source, url): resolve(source, url, anchor, files, ids) for source, url, anchor in links}
    check_dimensions(site, assets, resolved)
    return texts
