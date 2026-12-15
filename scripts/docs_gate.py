"""Check the release guide and evidence register against the offline candidate."""
from hashlib import sha256
from html import unescape
from pathlib import Path
import re
import unicodedata
from urllib.parse import unquote, urlsplit


DOCUMENTS = ("README.md", "docs/CLAIMS.md")
INPUTS = ("data/portfolio_registry.json", "data/media_manifest.json", "data/samples_manifest.json")
ORIGIN = "https://veyrit.github.io"
SNAPSHOT = ORIGIN + "/ops-pipeline-dashboard/"
COMMON = (
    "100% synthetic", "Six packages use only the standard library.",
    "Two packages each pin one direct runtime dependency.", "openpyxl==3.1.5", "pypdf==6.21.4",
    "/case-studies/ops-pipeline-dashboard/", "published interactive snapshot (2026-12-03 data vintage)",
    SNAPSHOT, "scripts/verify_candidate.py",
    "26 synthetic sample artifacts (including the 8-page PDF page-1 preview) and 12 evidence cards",
    "+faststart", "moov before mdat", "first 64 KiB",
    "delaying playback startup or requiring extra tail range seeks before metadata parses",
    "scripts/svg_gate.py", "Fraction", "generated poster SVGs", "mark.svg", "8 px",
    "imported architecture.svg diagrams", "XML safety", "exact byte/SHA-256 identity",
)
U6_BOUNDARIES = (
    "When push and poll feeds share a configured ordering namespace and comparable monotonic "
    "sequence numbers, entity watermarks prevent an older version from displacing a newer one.",
    "Poll and delivery URLs require the literal IPv4 loopback address in the form "
    "http://127.0.0.1:<port>/<path>, with an explicit port and a permitted path.",
    "Detecting privileged SQLite database rewrites requires external retention of both "
    "hash-chain heads. Keep the delivery policy to check historical lease and retry schedules.",
    "per-entity head-of-line blocking", "Newer events for an entity wait behind an unfinished "
    "or dead-lettered predecessor until recovery or operator replay settles it",
)
U6_FORBIDDEN = re.compile(
    r"\blocalhost\b|::1|\bipv6\b|\b127\.0\.0\.(?!1\b)\d+\b|\b127\.(?!0\.0\.1\b)\d+\.\d+\.\d+\b|"
    r"both hash-chain heads and the delivery policy",
    re.I,
)


def check_u6_forbidden(text, where):
    norm = unicodedata.normalize("NFKC", text).replace("`", "")
    flat = " ".join("".join(c for c in norm if unicodedata.category(c) != "Cf").split())
    if U6_FORBIDDEN.search(flat):
        raise ValueError(f"prohibited U6 host or policy claim in {where}")


# Critical qualifications must remain in the relevant section, even where
# more than one project mentions the same concept or benchmark host.
BOUNDARIES = {
    "reconciliation-engine": ("two CSV ledgers in memory", "USD integer cents", "Write-only export",
                              "1,048,575", "full schema v4 CLI", "startup through export",
                              "100,000 synthetic rows per side", "Huawei Step 67",
                              "without flushing OS caches", "57.883 s", "65.203 s",
                              "Lenovo Debian 13 run at ac632062ef5378dd0dae3bf6e663c08dcdc10822 took 44.086 s",
                              "preserves matching outcomes", "archive bytes may vary"),
    "invoice-extraction-pipeline": ("documented USD text format", "two single-page text-PDF layouts",
                                    "Scans, encrypted PDFs and unsupported layouts go to human review",
                                    "800 pass / 400 review",
                                    "neither OCR nor LLM accuracy", "SUBTOTAL_HALF_UP", "PER_LINE_HALF_UP",
                                    "one fresh CLI process with normal OS file caches"),
    "ops-pipeline-dashboard": ("Client-side filters narrow evidence rows", "retain full dataset totals",
                               "Huawei medians are from 43326e7e6484a63c508e399a78b5737198200166",
                               "Lenovo Debian 13 medians are from b2e6b71fe227804e0c4e4376e19ee87fb8f43993"),
    "zero-trust-mcp": ("Two fixed read-only tools", "list_orders", "region_totals", "rollback-journal",
                       "no natural-language SQL generation", "60/10s", "downstream AI host controls user authorization",
                       "trusted out-of-band checkpoint",
                       "At commit 84fce25ca552a6819f903c706b06a3d26376b3c0, the 1,000-row region_totals "
                       "summary over stdio MCP had a Huawei three-trial p50 of 44.237 ms.",
                       "Lenovo Debian 13 reported 18.141 ms at commit b665e66a6ab45865fe00ea2b65d6536d759bdb3b."),
    "data-cleaner-scrambler": ("policy-scoped pseudonymization", "same derived entity offset",
                               "Cross-entity intervals can shift", "Unruled columns pass through",
                               "linkable within a shared domain and namespace",
                               "raw JSON arrays", "HMACs only", "5,000-row stress oracle", "50,000-row"),
    "webhook-sync-bridge": ("post-POST worker crash", "target receiver to persist and honor Idempotency-Key "
                            "atomically with the effect", "historical v1.0.0 Step 4",
                            "runtime logic stayed unchanged", "changed the wheel hash", *U6_BOUNDARIES),
    "executive-reporting-engine": ("exact integer cents with 0 floats", "±900,719,925,474,099 cents",
                                   "53-bit binary64 integer-cent domain", "approximately in IEEE-754 binary64",
                                   "rounded to 2 decimal places", "before two-pass verifier hardening",
                                   r"Non-ASCII PDF text uses visible \uXXXX escapes up to U+FFFF and \UXXXXXXXX escapes above it.",
                                   "historical Step 4", "182 ms",
                                   "4-file report pack generated from 50,000 ledger rows"),
    "data-qa-harness": ("10 lower order-statistic quantiles", "p10..p90 plus p95", "0-indexed",
                        "(q * (n - 1)) // 100", "cannot prove business harm",
                        "rc=0 even on a consistent FAIL bundle",
                        "409eecf0a6030910da85d9a31f38f3318fa46bbc", "1,027 ms",
                        "3-file regression bundle generated from 50,000 input rows"),
}


def local_path(root, base, target):
    """Resolve repository paths lexically, rejecting symlinks before descending."""
    if target == SNAPSHOT:
        return
    url = urlsplit(target)
    if url.scheme or url.netloc:
        if not target.startswith(ORIGIN + "/"):
            if url.scheme in {"https", "http"} and url.netloc:
                return
            raise ValueError(f"unsupported documentation link {target}")
    path = unquote(url.path, errors="strict")
    if not path:
        return  # Same-document fragment.
    route = path.startswith("/")
    current = root / "site" if route else base
    for part in Path(path.lstrip("/")).parts:
        if part == ".." and not route and current != root:
            current = current.parent
            continue
        if part in {".git", ".."} or "\\" in part or "\0" in part:
            raise ValueError(f"unsafe documentation path {target}")
        current /= part
        if current.is_symlink():
            raise ValueError(f"symlink in documentation path {target}")
    if route and path.endswith("/"):
        current /= "index.html"
    if current.is_symlink() or not current.exists() or (not route and path.endswith("/") and not current.is_dir()):
        raise ValueError(f"missing documentation path {target}")


def check_paths(root, document, text):
    # Inline links and reference definitions are relative to the source document.
    for target in re.findall(r"(?:\]\(|^\s*\[[^\]\n]+\]:\s*)<?([^)\s>]+)", text, re.M):
        local_path(root, document.parent, target)
    # Inline code paths and command examples are relative to the checkout root.
    code = re.findall(r"(?<!`)`([^`\n]+)`(?!`)", text)
    code.extend(re.findall(r"^python3\.13 .+$", text, re.M))
    for token in code:
        if token.startswith("python3.13 "):
            for argument in token.split()[1:]:
                if argument.endswith(".py") or "/" in argument:
                    local_path(root, root, argument)
        elif (token == "LICENSE" or re.fullmatch(r"[\w.-]+\.[a-zA-Z]\w*", token)
              or re.match(r"^(?:[\w.-]+)?/", token)):
            local_path(root, root, token)


def check_releases(text, projects, readme):
    expected = []
    for p in projects:
        slug, order, tier = p["slug"], p["order"], p["tier"]
        tag, commit = p["version"], p["release_commit"]
        tests, mutations = p["tests_passed"], p["mutations_killed"]
        if readme:
            deps = p["runtime_dependencies"]
            runtime = f"`{deps[0]}`" if deps else "Stdlib only"
            route = f"[{slug}]({ORIGIN}/case-studies/{slug}/)"
            expected.append(f"| {order} | {tier} | {route} | `{tag}` | `{commit}` | {runtime} | {tests} / {mutations} |")
        else:
            label = "F" if tier == 1 else "U"
            expected.append(f"### {label}{order} · {slug}\n\n`{tag}` · `{commit}` · {tests} tests passed · "
                            f"{mutations}/{mutations} mutations killed")
    pattern = r"^\| \d+ \| .+$" if readme else r"^### .+\n\n.+$"
    entries = re.findall(pattern, text, re.M)
    if entries != expected:
        raise ValueError("documentation release inventory mismatch")
    if not readme:
        for p, section in zip(projects, text.split("\n### ")[1:], strict=True):
            require(section, BOUNDARIES[p["slug"]], p["slug"])
            if p["slug"] == "webhook-sync-bridge":
                check_u6_forbidden(section, p["slug"])


def require(text, terms, name):
    flat = " ".join(text.replace("`", "").split())
    for term in terms:
        if term not in flat:
            raise ValueError(f"{name} missing {term!r}")


def verify_docs(root, projects, site_sha256):
    from verify_site import INERT, screen

    digests = {name: sha256((root / name).read_bytes()).hexdigest() for name in INPUTS}
    digests["site_sha256"] = site_sha256
    for name in DOCUMENTS:
        path = root / name
        if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
            raise ValueError(f"missing or unsafe document {name}")
        text = path.read_text(encoding="utf-8")
        decoded = unquote(unescape(text)).replace("**", "").replace("`", "")
        screen(decoded, name)
        if INERT.search(decoded):
            raise ValueError(f"unsafe URI or active content in {name}")
        readme = name == "README.md"
        check_releases(text, projects, readme)
        require(text, COMMON, name)
        if readme:
            require(text, ("python3.13 -I -B scripts/verify_candidate.py", "scripts/http_range_gate.py --serve",
                           "pages.yml", "secret-scan.yml", "MIT License", "Copyright (c) 2026 veyrit"), name)
        else:
            require(text, ("75-file", "4.5:1", "HTTP 206", "first 64 KiB", "26 synthetic sample artifacts",
                           "12 evidence cards", "4 ms coarse-clock simulations", "trusted-parent and stable-input",
                           "no atomic multi-file filesystem snapshot", "no universal kernel guarantee", "Slice 5"), name)
        for key, digest in digests.items():
            row = f"| `{key}` | `{digest}` |"
            if text.splitlines().count(row) != 1:
                raise ValueError(f"{name} digest mismatch for {key}")
        check_paths(root, path, text)
