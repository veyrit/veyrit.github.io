"""Offline release evidence, geometry, navigation and byte-for-byte publication gate."""
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import build_site
from docs_gate import U6_BOUNDARIES, check_u6_forbidden, verify_docs
from html_gate import verify_html
from layout_gate import verify_layout
from media_gate import verify_media
from registry import load_registry
from samples_gate import EVIDENCE, verify_samples
from svg_gate import verify_svg


U8_PAGE = "case-studies/data-qa-harness/index.html"
U6_PAGE = "case-studies/webhook-sync-bridge/index.html"
BANNED = re.compile(
    r"zero[- ]defect|bulletproof|100\s*%\s*safe|enterprise[- ]grade|nearest[- ]rank|"
    r"terminology correction\s*:\s*the original recording|"
    r"ten deciles|2\s*\^\s*53\s*-\s*1|275,?267\s*rows\s*/\s*s|deliver once|"
    r"todo|lorem ipsum|coming soon|live warehouse|universal anonymi[sz]ation|"
    r"byte-identical .?xlsx|all (?:8|eight) (?:projects|repositories|packages) "
    r"(?:have zero third-party|use only|are (?:pure )?stdlib)|"
    r"forcing full-file downloads|26 synthetic sample artifacts\s*\(\s*plus\b|"
    r"decimal fractions (?:are )?stored exactly", re.I
)
INERT = re.compile(r"(?:javascript|sidecar|file)\s*:|<\s*/?\s*(?:script|iframe|object|embed)\b|"
                   r"(?:\s|/)on[a-z0-9_-]+\s*=", re.I)
SECTIONS = (
    "Problem & Operational Scope", "Walkthrough", "Architecture Diagram",
    "Verified Benchmarks, Artifacts & Trust Boundaries", "Clean-Room Reproduction & GitHub Repository",
)
TWO_PASS = (
    "trusted-parent and stable-input assumptions", "tested metadata, closed-inventory, and byte changes "
    "between passes", "4 ms coarse-clock simulations", "no atomic multi-file filesystem snapshot",
    "no universal kernel guarantee",
)
GUARDS = {
    "reconciliation-engine": (
        "two CSV ledgers", "in memory", "USD integer cents", "write-only XLSX", "openpyxl==3.1.5",
        "1,048,575", "full schema v4 CLI", "startup through export", "100,000 synthetic rows per side",
        "Huawei Step 67", "without flushing OS caches", "57.883 s", "65.203 s",
        "Lenovo Debian 13 run at commit ac632062ef5378dd0dae3bf6e663c08dcdc10822 took 44.086 s",
        "Reordering rows or columns preserves matching outcomes",
        "no promise of identical XLSX archive bytes", "txn_id", "(account, ref)", "quarantine",
        "signed difference", "partial subtotal", "literal $0.00", "manifest.json",
    ),
    "invoice-extraction-pipeline": (
        "documented USD text format", "two single-page text-PDF layouts",
        "Scans, encrypted PDFs and unsupported layouts go to human review",
        "vendored pypdf==6.21.4", "800 pass / 400 review", "synthetic fixture composition",
        "neither OCR nor LLM accuracy", "SUBTOTAL_HALF_UP", "PER_LINE_HALF_UP",
        "one fresh CLI process with normal OS file caches", "Invented fields", "append-only SQLite",
        "source_document_id", "new content hash", "fresh decision",
    ),
    "ops-pipeline-dashboard": (
        "four feeds", "atomic SQLite transaction", "cumulative over-return", "Net order value", "published interactive snapshot (2026-12-03 data vintage)",
        "Client-side filters narrow evidence rows", "headline KPIs and the chart retain full dataset totals",
        "Huawei medians at commit 43326e7e6484a63c508e399a78b5737198200166",
        "Lenovo Debian 13 medians at commit b2e6b71fe227804e0c4e4376e19ee87fb8f43993",
    ),
    "zero-trust-mcp": (
        "Two fixed read-only tools, list_orders and region_totals", "local SQLite rollback-journal snapshot",
        "per-process rate limit is 60/10s", "downstream AI host", "user authorization",
        "closed schema", "SQLite authorizer", "four public columns", "denies SQL functions",
        "VM step budget", "16 KiB", "256 KiB", "fsync", "torn-tail recovery",
        "trusted out-of-band checkpoint",
        "At commit 84fce25ca552a6819f903c706b06a3d26376b3c0, the 1,000-row region_totals summary over stdio MCP had a Huawei 3-trial p50 of 44.237 ms.",
        "Lenovo Debian 13 reported 18.141 ms at commit b665e66a6ab45865fe00ea2b65d6536d759bdb3b.",
    ),
    "data-cleaner-scrambler": (
        "policy-scoped pseudonymization", "between dates sharing the same derived entity offset",
        "Cross-entity intervals can shift", "Unruled columns pass through",
        "linkable within a shared domain and namespace", "raw JSON array in quarantine",
        "HMAC-only quarantine", "5,000-row stress", "50,000-row", "closed JSON policy",
        "64-digit precision", "every colliding row", "HMAC-SHA256", "pseudonym_id", "date_shift",
        "rejection sampling", "200:1", "XML depth at 32", "renameat2(RENAME_NOREPLACE)", "verify-receipt",
    ),
    "webhook-sync-bridge": (
        "post-POST worker crash", "duplicate target side effect",
        "target receiver to persist and honor Idempotency-Key atomically with the effect",
        "v1.0.1", "403 tests passed", "169/169 mutations killed", "historical v1.0.0 Step 4",
        "5,000-event", "webhook_bridge/*.py runtime logic stayed unchanged",
        "1.0.1 package metadata changed the wheel hash", "Raw-byte HMAC", "retiring keys",
        "entity watermarks", "fresh random fencing token", "repeatable lease nonces", "at least 8 px",
        "hash-chained admission and delivery ledgers", "dead-letter queue", "verify-ledger",
        *U6_BOUNDARIES,
    ),
    "executive-reporting-engine": (
        "exec_report computes in exact integer cents (0 floats)", "±900,719,925,474,099 cents",
        "53-bit binary64 integer-cent domain", "most decimal fractions approximately in IEEE-754 binary64",
        "rounded to 2 decimal places",
        r"Non-ASCII PDF text uses visible \uXXXX escapes up to U+FFFF and \UXXXXXXXX escapes above it.",
        "182 ms", "historical Step 4",
        "pre-two-pass verifier hardening", "4-file report pack generated from 50,000 ledger rows",
        "four-sheet XLSX", "eight-page PDF", "summary.json", "atomic publication", "verify-pack",
        *TWO_PASS,
    ),
    "data-qa-harness": (
        "10 lower order-statistic quantiles", "p10..p90 plus p95", "0-indexed",
        "(q * (n - 1)) // 100", "409eecf0a6030910da85d9a31f38f3318fa46bbc",
        "1,027 ms", "3-file regression bundle generated from 50,000 input rows",
        "verify-bundle artifact-integrity pass returns rc=0 even on a consistent FAIL bundle",
        "dataset quality verdict", "flags configured baseline differences", "cannot prove business harm",
        "Composite foreign keys", "grouped sums", "bisect_right", "<= cutpoint", "integer basis points",
        "total variation distance", "publishes the FAIL bundle before returning exit code 1",
        *TWO_PASS,
    ),
}


def screen(text, name):
    text = unicodedata.normalize("NFKC", text).translate(str.maketrans("‐‑–—−", "-----"))
    flat = " ".join("".join(c for c in text if unicodedata.category(c) != "Cf").split())
    if BANNED.search(flat):
        raise ValueError(f"prohibited copy in {name}")


def require_terms(text, terms, where):
    for term in terms:
        if term not in text:
            raise ValueError(f"{where} missing {term!r}")


def check_copy(projects, pages):
    screen(json.dumps(projects, ensure_ascii=False), "registry")
    for path, text in pages.items():
        screen(text, path)
        if path == U6_PAGE:
            check_u6_forbidden(text, path)
    home = pages["index.html"]
    require_terms(home, ("100% synthetic", "Six packages use only", "other two each pin one",
                         "published interactive snapshot (2026-12-03 data vintage)"), "homepage")
    for p in projects:
        slug = p["slug"]
        path = f"case-studies/{slug}/index.html"
        text = pages[path]
        positions = [text.find(heading) for heading in SECTIONS]
        if -1 in positions or sorted(positions) != positions:
            raise ValueError(f"{slug} missing or misordered sections")
        walkthrough = text[positions[1]:positions[2]]
        require_terms(walkthrough, ("Workflow summary",), slug)
        evidence = text[:positions[-1]]
        for key in ("version", "release_commit", "release_tree", "wheel_filename", "wheel_sha256",
                    "architecture_svg_sha256", "release_mp4_filename", "release_mp4_sha256", "benchmark_summary"):
            if p[key] not in evidence:
                raise ValueError(f"{slug} missing {key}")
        require_terms(evidence, ("Synthetic data", "Open full diagram", f'{p["tests_passed"]} tests passed',
                                 f'{p["mutations_killed"]} mutations killed',
                                 *(f'{p[key]} bytes' for key in ("architecture_svg_bytes", "wheel_bytes",
                                                                 "release_mp4_bytes"))), slug)
        require_terms(evidence, GUARDS[slug], slug)
        if p["order"] in (4, 6):
            lead = GUARDS[slug][:3] if p["order"] == 6 else GUARDS[slug][:2]
            require_terms(text[positions[0]:positions[1]], lead, slug)
            require_terms(home, lead, "homepage")
        require_terms(text[positions[-1]:], ("git clone", p["release_commit"], "sha256sum -c -"), slug)


def check_routes(site, projects):
    home = (site / "index.html").read_text(encoding="utf-8")
    expected = {"poster": 8, "card": 8, "info": 8, "grid": 2, "metrics": 1}
    if any(home.count(f'class="{name}"') != count for name, count in expected.items()):
        raise ValueError("expected eight poster cards")
    for p in projects:
        slug = p["slug"]
        repo = "https://github.com/veyrit/" + slug
        case = f"case-studies/{slug}/"
        html = (site / case / "index.html").read_text(encoding="utf-8")
        video = f'{repo}/releases/download/{p["version"]}/{p["release_mp4_filename"]}'
        diagram = f"/assets/diagrams/{slug}-architecture.svg"
        require_terms(home, (f'href="/{case}"', f'src="/assets/posters/{slug}-card.svg"',
                             f'href="{repo}"'), "homepage")
        require_terms(html, (f'href="{video}"', f'src="{diagram}"', f'href="{diagram}"',
                             f'href="{repo}/releases/tag/{p["version"]}"',
                             f'href="{repo}/tree/{p["release_commit"]}"',
                             f'git clone --branch {p["version"]} --depth 1 {repo}.git source'), slug)
        require_terms(html, ("<h2>Walkthrough</h2>",
                             "30 fps</p>\n<h3>Workflow summary</h3>"), slug)
        if html.count("<li>") != 5 or html.count("<h2>") != 5:
            raise ValueError(f"{slug} needs five workflow steps and five sections")
        if "live_snapshot_url" in p:
            for source in (home, html):
                require_terms(source, (f'href="{p["live_snapshot_url"]}"',), slug)


# Keep evidence that the offline parser cannot reconstruct (including the audio
# measurements) tied to the reviewed derivatives even if a file is re-hashed.
FROZEN_MANIFESTS = {
    "media_manifest.json": "f04344738e64d88843b4fc0dcefed764cd222631f6d1fbe5ab3474bb963090d6",
    "samples_manifest.json": "d28b980ad42492a70cd4ed1cc282d2c035a85dde7f62f06646947d9291b1c008",
}


def check_outputs(root, projects, pages):
    _, media = verify_media(root, projects)
    _, samples, previews = verify_samples(root, projects)
    for p in projects:
        slug = p["slug"]
        key = f"case-studies/{slug}/index.html"
        html = (root / "site" / key).read_text(encoding="utf-8")
        body = pages[key]
        recording = body[body.index(SECTIONS[1]):body.index(SECTIONS[2])]
        web = media[slug]
        high_source = p["release_mp4_profile"] == "High"
        expected_provenance = (
            "Lossless faststart remux with the original video and audio streams."
            if high_source else
            "H.264 High yuv420p web transcode with faststart and the original audio stream."
        )
        wrong_provenance = (
            "H.264 High yuv420p web transcode" if high_source else "Lossless faststart remux"
        )
        require_terms(recording, (web["web_sha256"], f'{web["web_bytes"]} bytes',
                                  p["release_mp4_sha256"], f'{p["release_mp4_bytes"]} bytes',
                                  expected_provenance), slug)
        if wrong_provenance in recording:
            raise ValueError(f"{slug} mismatched recording provenance")
        if slug in samples:
            caption, headers, rows = previews[slug]
            # Check every visible cell in order, independently of the HTML generator.
            table = " ".join([caption, *headers, *(cell for row in rows for cell in row)])
            require_terms(body, (table,), f"{slug} preview")
            for record in samples[slug]:
                name = record["filename"]
                require_terms(html, (f'href="/assets/samples/{slug}/{name}" download',), slug)
                require_terms(body, (name, f'{record["bytes"]} bytes', record["sha256"]), slug)
        if slug == "executive-reporting-engine":
            pack = f"/assets/samples/{slug}/executive-pack"
            require_terms(html, (f'<a href="{pack}.pdf"><img src="{pack}-page1.png" '
                                 'width="1650" height="1275"',), "board preview")
        if slug in EVIDENCE:
            require_terms(html, ('<div class="evidence">',), slug)
            width, height, _ = EVIDENCE[slug]
            for phase in ("before", "after"):
                require_terms(body, (p[f"{phase}_png_sha256"],), slug)
                require_terms(html, (f'src="/assets/evidence/{slug}/{phase}.png" '
                                     f'width="{width}" height="{height}"',), slug)
    for name, digest in FROZEN_MANIFESTS.items():
        if sha256((root / "data" / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"frozen provenance changed in {name}")


def verify(root=ROOT):
    projects = load_registry(root)
    site = root / "site"
    files = build_site.inventory(site)
    minimum = {}
    digest = sha256()
    for name in sorted(files):
        content = (site / name).read_bytes()
        digest.update(name.encode() + b"\0" + sha256(content).digest())
        if name.endswith((".mp4", ".png", ".xlsx", ".pdf")):
            continue  # Binary payloads have dedicated structural and digest checks below.
        raw = content.decode("utf-8")
        if INERT.search(unescape(raw)):
            raise ValueError(f"active content or unsafe URI in {name}")
        if name.endswith(".html"):
            screen(unescape(raw), name)
            if name == U6_PAGE:
                check_u6_forbidden(unescape(raw), name)
        if name.endswith(".svg"):
            kind = "diagram" if "/diagrams/" in name else "poster" if "/posters/" in name else "mark"
            for key, gap in verify_svg(content, kind).items():
                minimum[key] = min(gap, minimum.get(key, gap))
    pages = verify_html(site)
    layout = verify_layout(site)
    check_copy(projects, pages)
    check_routes(site, projects)
    check_outputs(root, projects, pages)
    build_site.build(root, check=True)
    verify_docs(root, projects, digest.hexdigest())
    return {**layout, "projects": len(projects), "files": len(files), "html": len(pages),
            "svg": sum(name.endswith(".svg") for name in files),
            "web_mp4": sum(name.endswith(".mp4") for name in files),
            "evidence_png": sum(name.startswith("assets/evidence/") for name in files),
            "preview_png": sum(name.startswith("assets/samples/") and name.endswith(".png") for name in files),
            "samples": sum(name.startswith("assets/samples/") for name in files),
            "min_px": {key: str(value) for key, value in minimum.items()},
            "site_sha256": digest.hexdigest()}


if __name__ == "__main__":
    try:
        print(json.dumps(verify(), sort_keys=True))
    except (OSError, ValueError) as exc:
        sys.exit(f"Site verification failed — {exc}")
    print("SITE GATES PASS")
