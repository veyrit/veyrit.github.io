"""Check the site's static HTML subset and resolve links without making requests."""

from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit


VOID = set("area base br col embed hr img input link meta param source track wbr".split())
BLOCKED = set("script iframe object embed base style noscript template svg math".split())
HEAD = {"meta", "title", "link"}
BLOCK = set(
    "header footer main section nav article aside div p br hr li dt dd h1 h2 h3 h4 h5 h6 "
    "figure figcaption address blockquote pre caption th td tr details summary".split()
)
DANGEROUS = re.compile(r"(?:javascript|file|sidecar|vbscript|data):", re.I)
SNAPSHOT = "https://veyrit.github.io/ops-pipeline-dashboard/"


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.stack = []
        self.seen = set()
        self.ids = set()
        self.links = []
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

    def handle_data(self, data):
        if "title" in self.stack:
            self.title.append(data)
        elif "body" in self.stack:
            self.text.append(data)
        elif data.strip():
            self.fail("text outside body or title")

    def handle_starttag(self, tag, attrs):
        if tag in BLOCKED:
            self.fail(f"blocked <{tag}>")
        if tag == "video" and self.path == "index.html":
            self.fail("homepage video")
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
        if tag == "img" and (not fields.get("alt", "").strip() or "src" not in fields):
            self.fail("require image src and alt")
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

    def handle_startendtag(self, tag, attrs):
        if tag not in VOID:
            self.fail(f"self-closing <{tag}>")
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if not self.stack or self.stack.pop() != tag:
            self.fail(f"unexpected </{tag}>")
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


def css_links(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    if re.search(r"\\|@import|@font-face|image-set\s*\(|https?:|//", css, re.I):
        raise ValueError("external or unsupported CSS resource")
    for start in re.finditer(r"\burl\s*\(", css, re.I):
        token = re.match(r"""\s*(?:"([^"]*)"|'([^']*)'|([^'"()\s]+))\s*\)""", css[start.end():])
        if not token:
            raise ValueError("invalid CSS url()")
        yield next(group for group in token.groups() if group is not None)


def verify_html(site: Path) -> dict[str, str]:
    files = {p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file()}
    texts, ids, links = {}, {}, []
    for path in sorted(files):
        if path.endswith(".html"):
            page = Page(path)
            texts[path] = page.parse((site / path).read_text(encoding="utf-8"))
            ids[path] = page.ids
            links.extend((path, value, anchor) for value, anchor in page.links)
        if path.endswith(".css"):
            css = (site / path).read_text(encoding="utf-8")
            links.extend((path, url, False) for url in css_links(css))
    for source, url, anchor in links:
        resolve(source, url, anchor, files, ids)
    return texts
