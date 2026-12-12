"""Build from verified local assets and frozen manifests, with no network or parent lookups."""
import argparse
from hashlib import sha256
from html import escape
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from artwork import MARK, POSTERS
from registry import PINS, load_registry
from media_gate import media_path, verify_media
from samples_gate import EVIDENCE, sample_paths, verify_samples
from svg_gate import svg_size
from studies import ENGINEERING, EVIDENCE_TEXT, SAMPLE_NOTES, STUDIES, U8_TERMINOLOGY_NOTE

GITHUB = "https://github.com/veyrit/"
TIERS = ("End-to-End Systems", "Focused Specialist Utilities")


def page(title, body):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} · veyrit</title>
<link rel="icon" href="/assets/mark.svg" type="image/svg+xml">
<link rel="stylesheet" href="/assets/style.css">
</head>
<body>
<a class="skip" href="#content">Skip to content</a>
<header><div class="wrap bar">
<a class="wordmark" href="/"><img src="/assets/mark.svg" width="96" height="96" alt="V monogram">veyrit</a>
<nav aria-label="Primary"><a href="/#systems">Systems</a><a href="/#verification">Verification &amp; Scope</a><a href="{GITHUB}">GitHub ↗</a></nav>
</div></header>
<main id="content" class="wrap">
{body}
</main>
<footer><div class="wrap bar"><span>© 2026 veyrit</span><a href="/#systems">All systems ↑</a></div></footer>
</body>
</html>
"""


def snapshot(p):
    if "live_snapshot_url" not in p:
        return ""
    return (f'<p class="snapshot">Explore the <a href="{p["live_snapshot_url"]}">published interactive '
            f'snapshot ({p["live_snapshot_vintage"]} data vintage)</a>.</p>')


def badges(p):
    dep = ", ".join(p["runtime_dependencies"]) or "Stdlib only"
    return (f'<div class="badges"><span>Tier {p["tier"]} · {p["version"]}</span>'
            f'<span>{escape(dep)}</span></div>')


def counts(p):
    n = p["mutations_killed"]
    killed = f"{n}/{n}" if p["slug"] == "webhook-sync-bridge" else str(n)
    extra = f' · {p["extra_cli_checks"]} CLI checks' if "extra_cli_checks" in p else ""
    return f'{p["tests_passed"]} tests passed · {killed} mutations killed{extra}'


def card(p):
    slug = p["slug"]
    s = STUDIES[slug]
    name = escape(s.name)
    return f"""<article class="card">
<img class="poster" width="960" height="600" src="/assets/posters/{slug}-card.svg" alt="{name} workflow">
<div class="info">
{badges(p)}
<h3>{name}</h3>
<p>{escape(s.lead)}</p>
{snapshot(p)}
<p class="counts">{counts(p)}</p>
<div class="links"><a class="action" href="/case-studies/{slug}/" aria-label="Read case study for {name}">Read case study →</a>
<a href="{GITHUB}{slug}" aria-label="{name} on GitHub">GitHub ↗</a></div>
</div>
</article>"""


def homepage(projects):
    tests = sum(p["tests_passed"] for p in projects)
    mutations = sum(p["mutations_killed"] for p in projects)
    groups = []
    for tier, label in enumerate(TIERS, 1):
        cards = "\n".join(card(p) for p in projects if p["tier"] == tier)
        groups.append(f"""<section class="tier" id="{'systems' if tier == 1 else 'utilities'}">
<h2><span>Tier {tier}</span> — {label}</h2>
<div class="grid">
{cards}
</div>
</section>""")
    return page("Business operations systems", f"""<section class="hero">
<p class="eyebrow">Systems portfolio &nbsp; / &nbsp; CPython 3.13</p>
<h1>Deterministic systems for <em>business operations.</em></h1>
<p class="lead">Financial reconciliation, reliable sync, executive reporting and guardrailed AI data infrastructure. Explore how each system works and where its guarantees end.</p>
<p>Public datasets are 100% synthetic. Six packages use only the CPython 3.13 standard library. The other two each pin one direct runtime dependency.</p>
</section>
<dl class="metrics" aria-label="Verification across the eight releases">
<div><dt>Released systems</dt><dd>8</dd></div>
<div><dt>Tests passed</dt><dd>{tests:,}</dd></div>
<div><dt>Mutations killed</dt><dd>{mutations:,}</dd></div>
<div><dt>Project licenses</dt><dd>MIT</dd></div>
</dl>
{groups[0]}
{groups[1]}
<section id="verification" class="scope">
<h2>Verification &amp; Scope</h2>
<p>Counts come from the eight tagged releases. A mutation counts as killed when a test catches an intentional change. Each case study names the exact source revision, links the release recording and lists SHA-256 digests for comparison.</p>
<p>Timings describe synthetic workloads on the named hosts. Hardware, data and measurement methods differ across projects. Start with the operational limits before applying a result to a different workload.</p>
</section>""")


def digest(label, value):
    return (f'<div class="digest"><span>{escape(label)}</span>'
            f'<code tabindex="0">{value}</code></div>')


def benchmark(summary):
    """Keep each registry sentence intact while making timings and long hashes scannable."""
    paragraphs = []
    for sentence in re.split(r"(?<=\.) ", summary):
        line = re.sub(r"\b[\da-f]{40}(?:[\da-f]{24})?\b",
                      r'<code tabindex="0">\g<0></code>', escape(sentence))
        line = re.sub(r"\b\d[\d,]*(?:\.\d+)? (?:ms|s|docs/s)\b", r"<strong>\g<0></strong>", line)
        paragraphs.append(f"<p>{line}</p>")
    return "\n".join(paragraphs)


def commands(p, study):
    return escape(f"""(
set -eu
export GIT_PAGER=cat PIP_NO_INDEX=1 PYTHONDONTWRITEBYTECODE=1
work=$(mktemp -d)
cd "$work"
git clone --branch {p["version"]} --depth 1 {GITHUB}{p["slug"]}.git source
cd source
test "$(git --no-optional-locks rev-parse HEAD)" = {p["release_commit"]}
test "$(git --no-optional-locks rev-parse 'HEAD^{{tree}}')" = {p["release_tree"]}
echo '{p["architecture_svg_sha256"]}  docs/architecture.svg' | sha256sum -c -
{study.reproduce}
)""")


def player(slug, web):
    path = "/" + web["web_path"]
    note = f"\n<p>{escape(U8_TERMINOLOGY_NOTE)}</p>" if slug == "data-qa-harness" else ""
    method = ("Lossless faststart remux with the original video and audio streams."
              if web["transform"] == "lossless_faststart_remux" else
              "H.264 High yuv420p web transcode with faststart and the original audio stream.")
    return f"""<video class="walkthrough" controls playsinline preload="none" width="1920" height="1200" poster="/assets/posters/{slug}-card.svg">
  <source src="{path}" type="video/mp4">
  <a href="{path}">Download web-compatible MP4</a>
</video>
<p class="file">Silent walkthrough · {web["web_duration_s"]} s · 1920 × 1200 · 30 fps</p>{note}
<h3>Workflow summary</h3>""", f"""<h3>Recording provenance</h3>
<p>{method}</p>
<p class="file"><a href="{path}" download>walkthrough-web.mp4</a> · {web["web_bytes"]} bytes</p>
{digest("Web MP4 SHA-256", web["web_sha256"])}"""


def evidence_cards(p):
    slug = p["slug"]
    if slug not in EVIDENCE:
        return ""
    width, height, _ = EVIDENCE[slug]
    figures = []
    for phase, alt in zip(("before", "after"), EVIDENCE_TEXT[slug], strict=True):
        url = f"/assets/evidence/{slug}/{phase}.png"
        figures.append(f"""<figure>
<a href="{url}"><img src="{url}" width="{width}" height="{height}" loading="lazy" alt="{escape(alt)}"></a>
<figcaption><a href="{url}">{phase.title()} · Full image</a></figcaption>
{digest(phase.title() + " PNG SHA-256", p[phase + "_png_sha256"])}
</figure>""")
    return '<h3>Before and after</h3>\n<div class="evidence">' + "\n".join(figures) + "</div>"


def preview_table(data):
    caption, columns, rows = data
    header = "".join(f'<th scope="col">{escape(label)}</th>' for label in columns)
    body = []
    for title, *values in rows:
        cells = "".join(f"<td>{escape(value)}</td>" for value in values)
        body.append(f'<tr><th scope="row">{escape(title)}</th>{cells}</tr>')
    return f"""<div class="table-scroll" tabindex="0">
<table><caption>{escape(caption)}</caption>
<thead><tr>{header}</tr></thead>
<tbody>{"".join(body)}</tbody></table></div>"""


def downloads(slug, records, preview):
    if not records:
        return ""
    links = []
    for file in records:
        filename = file["filename"]
        url = f"/assets/samples/{slug}/{filename}"
        links.append(f"""<div class="artifact">
<a href="{url}" download>{filename}</a> <span class="file">· {file["bytes"]} bytes</span>
{digest("SHA-256", file["sha256"])}
</div>""")
    introduction, details = SAMPLE_NOTES[slug]
    figure = ""
    if slug == "executive-reporting-engine":
        pack = f"/assets/samples/{slug}/executive-pack"
        figure = f"""
<figure>
<a href="{pack}.pdf"><img src="{pack}-page1.png" width="1650" height="1275" loading="lazy"
alt="Q4 executive scorecard with $229,570 operating income, a 51.94% operating margin and 46 material budget alerts."></a>
<figcaption>Page 1 of 8 · <a href="{pack}.pdf">Open the board report (PDF)</a></figcaption>
</figure>"""
    return f"""<h3 id="samples">Inspect the synthetic sample</h3>
{preview_table(preview)}
<p>{escape(introduction)}</p>
<p>{escape(details)}</p>{figure}
<h3>Download the sample files</h3>
{"".join(links)}"""


def case_study(p, web, records, preview, diagram_size):
    width, height = diagram_size
    slug = p["slug"]
    s = STUDIES[slug]
    repo = GITHUB + slug
    version = p["version"]
    video = f'{repo}/releases/download/{version}/{p["release_mp4_filename"]}'
    diagram = f"/assets/diagrams/{slug}-architecture.svg"
    playback, provenance = player(slug, web)
    jump = '<a href="#samples">Inspect sample outputs ↓</a>' if records else ""
    engineering = "\n".join(f"<h3>{escape(heading)}</h3>\n<p>{escape(text)}</p>"
                             for heading, text in ENGINEERING.get(slug, ()))
    scenes = "\n".join(f"<li>{escape(text)}</li>" for text in s.scenes)
    boundaries = "\n".join(f"<p>{escape(text)}</p>" for text in s.boundaries)
    notes = escape(p.get("dependency_notes", "This package uses only the CPython 3.13 standard library."))
    entry = "Module " + p["module_name"] if "module_name" in p else "Command " + p["cli_command"]
    setup = ""
    if slug == "reconciliation-engine":
        setup = (" Before running setup, export PIP_FIND_LINKS as the absolute directory of local "
                 "wheels matching requirements-build.txt and requirements-export.txt.")
    return page(s.name, f"""<article class="study">
<a href="/#systems">← Systems</a>
<h1>{escape(s.name)}</h1>
{badges(p)}
<p class="counts">Synthetic data · {counts(p)}</p>
<section id="scope">
<h2>Problem &amp; Operational Scope</h2>
<p class="lead">{escape(s.lead)}</p>
<p>{escape(s.scope)}</p>
{snapshot(p)}
<div class="links"><a href="#walkthrough">Watch the walkthrough ↓</a>{jump}</div>
{engineering}
</section>
<section id="walkthrough">
<h2>Walkthrough</h2>
{playback}
<ol>{scenes}</ol>
{provenance}
<a class="action" href="{video}">Download original release MP4 ↗</a>
<p class="file">{p["release_mp4_filename"]} · {p["release_mp4_bytes"]} bytes · {p["release_mp4_duration_s"]} s</p>
{digest("Release MP4 SHA-256", p["release_mp4_sha256"])}
</section>
<section id="architecture">
<h2>Architecture Diagram</h2>
<figure><img src="{diagram}" width="{width}" height="{height}" alt="Architecture of {escape(s.name)} from input to verified output">
<figcaption><a href="{diagram}">Open full diagram</a> · {p["architecture_svg_bytes"]} bytes</figcaption></figure>
{digest("Diagram SHA-256", p["architecture_svg_sha256"])}
</section>
<section id="verification">
<h2>Verified Benchmarks, Artifacts &amp; Trust Boundaries</h2>
{downloads(slug, records, preview)}
{evidence_cards(p)}
<h3>Operational limits</h3>
{boundaries}
<h3>Benchmark evidence</h3>
{benchmark(p["benchmark_summary"])}
<h3>Release evidence</h3>
<p><a href="{repo}/releases/tag/{version}">{version} release ↗</a> · {p["license"]} · CPython 3.13</p>
<p>{counts(p)}</p>
{digest("Release commit", p["release_commit"])}
{digest("Release tree", p["release_tree"])}
<p class="file">{p["wheel_filename"]} · {p["wheel_bytes"]} bytes</p>
{digest("Wheel SHA-256", p["wheel_sha256"])}
<p>{entry}. {notes}</p>
</section>
<section id="reproduce">
<h2>Clean-Room Reproduction &amp; GitHub Repository</h2>
<p>Start in a Linux shell with Git and CPython 3.13. The clone needs network access. The checks use the pinned source in a fresh temporary directory.{setup}</p>
<pre tabindex="0"><code>{commands(p, s)}</code></pre>
<a href="{repo}/tree/{p["release_commit"]}">View the release source on GitHub ↗</a>
</section>
</article>""")


def not_found(projects):
    links = "\n".join(f'<li><a href="/case-studies/{p["slug"]}/">{escape(STUDIES[p["slug"]].name)}</a></li>'
                      for p in projects)
    return page("Page not found", f"""<section class="hero">
<p class="eyebrow">404</p><h1>Page not found</h1>
<p><a href="/">Return home</a> or choose a case study.</p>
<ul>{links}</ul></section>""")


def expected_paths():
    names = {".nojekyll", "index.html", "404.html", "assets/style.css", "assets/mark.svg"}
    for slug in PINS:
        names.update((f"case-studies/{slug}/index.html", f"assets/posters/{slug}-card.svg",
                      f"assets/diagrams/{slug}-architecture.svg"))
    return names | sample_paths() | {media_path(slug) for slug in PINS}


def inventory(site, *, partial=False):
    files = expected_paths()
    dirs = {parent.as_posix() for name in files for parent in Path(name).parents}
    if site.is_symlink() or not site.is_dir():
        raise ValueError("unsafe or missing site root")
    seen = set()

    def visit(directory):
        for path in sorted(directory.iterdir()):
            name = path.relative_to(site).as_posix()
            if path.is_symlink():
                raise ValueError(f"symlink at {name}")
            if name in dirs and path.is_dir():
                visit(path)
            elif name in files and path.is_file() and path.stat().st_nlink == 1:
                seen.add(name)
            else:
                raise ValueError(f"unexpected or unsafe site entry {name}")

    visit(site)
    if not partial and seen != files:
        raise ValueError(f"missing files {sorted(files - seen)}")
    return seen


def diagram_bytes(site, p):
    path = site / f'assets/diagrams/{p["slug"]}-architecture.svg'
    content = path.read_bytes()
    if len(content) != p["architecture_svg_bytes"]:
        raise ValueError(f"wrong diagram size for {p['slug']}")
    if sha256(content).hexdigest() != p["architecture_svg_sha256"]:
        raise ValueError(f"wrong diagram digest for {p['slug']}")
    return content


def render(root, projects):
    media, recordings = verify_media(root, projects)
    samples, records, previews = verify_samples(root, projects)
    result = {
        **media, **samples,
        ".nojekyll": b"",
        "assets/mark.svg": MARK.encode(),
        "assets/style.css": (root / "scripts/style.css").read_bytes(),
        "index.html": homepage(projects).encode(),
        "404.html": not_found(projects).encode(),
    }
    for p, poster in zip(projects, POSTERS, strict=True):
        slug = p["slug"]
        diagram = diagram_bytes(root / "site", p)
        result[f"assets/diagrams/{slug}-architecture.svg"] = diagram
        result[f"assets/posters/{slug}-card.svg"] = poster().encode()
        result[f"case-studies/{slug}/index.html"] = case_study(
            p, recordings[slug], records[slug], previews[slug], svg_size(diagram)).encode()
    if result.keys() != expected_paths():
        raise ValueError("generator inventory drift")
    return result


def build(root, *, check):
    site = root / "site"
    existing = inventory(site, partial=not check)
    expected = render(root, load_registry(root))
    for name, content in sorted(expected.items()):
        path = site / name
        if name in existing and path.read_bytes() == content:
            continue
        if check or name.startswith(("assets/diagrams/", "assets/media/", "assets/evidence/", "assets/samples/")):
            raise ValueError(f"generated bytes differ at {name}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return expected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail on drift without writing")
    try:
        build(ROOT, check=parser.parse_args().check)
    except (ValueError, OSError) as exc:
        sys.exit(f"Build failed — {exc}")
    print("SITE BUILD PASS")
