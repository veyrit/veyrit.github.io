"""Run each single-edit mutant with its regression test in a fresh isolated interpreter."""
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

# Each target test exercises the affected rule directly. A syntax error, import
# error or an unrelated byte-drift check cannot substitute for a failed assertion.
HTML = "test_html_and_links.HtmlTests."
BUILD = "test_build_determinism.BuildTests."
COPY = "test_epistemic_guardrails.CopyTests."
SVG = "test_svg_geometry.GeometryTests."
REGISTRY = "test_registry.RegistryTests."
MUTATIONS = (
    ("html_gate", "if target not in files:", "if False:", HTML + "test_missing_link"),
    ("html_gate", "if fragment and fragment not in ids.get(target, set()):",
     "if False:", HTML + "test_missing_fragment"),
    ("html_gate", "if tag in BLOCKED:", "if tag in BLOCKED - {'script'}:", HTML + "test_script"),
    ("html_gate", "if not anchor or not approved:", "if not approved:", HTML + "test_external_asset"),
    ("html_gate", 'if tag == "video" and self.path == "index.html":', "if False:", HTML + "test_home_video"),
    ("html_gate", 'if key.startswith("on") or key in {', "if key in {", HTML + "test_attributes"),
    ("build_site", 'if sha256(content).hexdigest() != p["architecture_svg_sha256"]:',
     "if False:", REGISTRY + "test_diagram_digest"),
    ("build_site", 'if len(content) != p["architecture_svg_bytes"]:',
     "if False:", REGISTRY + "test_diagram_size"),
    ("build_site", "if path.is_symlink():", "if False:", BUILD + "test_symlinks"),
    ("build_site", "if not partial and seen != files:", "if False:", BUILD + "test_nojekyll"),
    ("build_site", "if name in existing and path.read_bytes() == content:",
     "if name in existing:", BUILD + "test_bytes"),
    ("svg_gate", "if text_stroke < 8:", "if text_stroke < 7:", SVG + "test_stroke_threshold"),
    ("svg_gate", "if text_viewbox < 8:", "if text_viewbox < 7:", SVG + "test_viewbox_threshold"),
    ("svg_gate", "if text_text < 4:", "if text_text < 3:", SVG + "test_text_threshold"),
    ("svg_gate", "if min(margins) < 8:", "if min(margins) < 7:", SVG + "test_mark"),
    ("verify_site", "if BANNED.search(flat):", "if False:", COPY + "test_hype"),
    ("verify_site", "require_terms(evidence, GUARDS[slug], slug)", "pass", COPY + "test_guardrails"),
    ("verify_site", "if p[key] not in evidence:", "if p[key] not in text:",
     COPY + "test_commands_cannot_substitute_for_evidence"),
    ("verify_site", "if INERT.search(unescape(raw)):", "if False:", BUILD + "test_global_uri"),
    ("registry", "if sha256(canonical).hexdigest() != PINS[slug]:", "if False:",
     REGISTRY + "test_valid_shape_wrong_evidence"),
)


def worker(name):
    sys.path.insert(0, str(ROOT / "tests"))
    loader = unittest.TestLoader()
    if name == "all":
        suite = loader.discover(str(ROOT / "tests"))
    else:
        suite = loader.loadTestsFromName(name)
    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log).run(suite)
    print(json.dumps(dict(ran=result.testsRun, failures=len(result.failures), errors=len(result.errors),
                          skipped=len(result.skipped), unexpected=len(result.unexpectedSuccesses))))
    if not result.wasSuccessful():
        sys.stderr.write(log.getvalue())


def run(test="all", edit=None):
    with tempfile.TemporaryDirectory(prefix="veyrit-gate-", dir="/tmp") as tmp:
        base = Path(tmp)
        for name in ("data", "scripts", "site", "tests"):
            shutil.copytree(ROOT / name, base / name, symlinks=True)
        if edit:
            module, old, new = edit
            path = base / f"scripts/{module}.py"
            source = path.read_text(encoding="utf-8")
            if old == new or source.count(old) != 1:
                raise ValueError(f"expected a unique change in {module} at {old!r}")
            path.write_text(source.replace(old, new, 1), encoding="utf-8")
        proc = subprocess.run([sys.executable, "-I", "-B", "scripts/verify_mutations.py", "--worker", test],
                              cwd=base, capture_output=True, text=True, timeout=90)
        if proc.returncode:
            raise ValueError(f"worker failed for {test}\n{proc.stderr}")
        counts = json.loads(proc.stdout)
        if (counts["ran"] < 1 or counts["errors"] or counts["skipped"] or counts["unexpected"]
                or (counts["failures"] < 1 if edit else counts["failures"] != 0)):
            raise ValueError(f"invalid result for {test} {counts}\n{proc.stderr}")
        return counts


def main():
    before = run()
    print(f'Clean control passed with {before["ran"]} tests', flush=True)
    for module, old, new, test in MUTATIONS:
        counts = run(test, (module, old, new))
        print(f'KILLED {module} {test} ran={counts["ran"]} failures={counts["failures"]} errors=0', flush=True)
    if run() != before:
        raise ValueError("clean controls differ")
    total = len(MUTATIONS)
    print(f"MUTATIONS PASS {total}/{total}; clean controls passed before and after")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        worker(sys.argv[2])
    else:
        try:
            main()
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            sys.exit(f"Mutation verification failed — {exc}")
