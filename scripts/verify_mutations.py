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
MEDIA = "test_media_gate.MediaTests."
SAMPLES = "test_samples_and_pngs.SampleTests."
PLAYER = "test_video_and_tables.PlayerTests."
CLEANER = "test_cleaner_sample.CleanerTests."
BRIDGE = "test_bridge_sample.BridgeTests."
REPORT = "test_report_sample.ReportTests."
QA = "test_qa_sample.QaTests."
INTRINSIC = "test_intrinsic.IntrinsicTests."
LAYOUT = "test_layout_gate.LayoutTests."
HTTP = "test_http_range_gate.HttpTests."
DOCS = "test_docs_gate.DocsTests."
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
    ("media_gate", 'if kinds.index(b"moov") >= kinds.index(b"mdat"):', "if False:", MEDIA + "test_faststart"),
    ("media_gate", "if config[1] != 100:", "if False:", MEDIA + "test_profile"),
    ("media_gate", 'if unpack_from(">HH", entry, 24) != (1920, 1200):', "if False:", MEDIA + "test_dimensions"),
    ("media_gate", 'if sha256(content).hexdigest() != record["web_sha256"]:', "if False:",
     MEDIA + "test_media_digest"),
    ("samples_gate", 'if struct.unpack_from(">II", content, 16) != (width, height):', "if False:",
     SAMPLES + "test_png_dimensions"),
    ("samples_gate", "if sha256(content).hexdigest() != digest:", "if False:", SAMPLES + "test_png_digest"),
    ("samples_gate", 'if not isinstance(record, dict) or record.get("sha256") != sha256(content).hexdigest():',
     "if False:", SAMPLES + "test_sample_digest"),
    ("samples_gate", 'if sha256(canonical(doc)).hexdigest() != recorded:', "if False:",
     SAMPLES + "test_invoice_manifest_body"),
    ("verify_site", 'require_terms(body, (table,), f"{slug} preview")', "pass", SAMPLES + "test_published_preview"),
    ("html_gate", "if fields != required_player:", "if False:", PLAYER + "test_required_attributes"),
    ("html_gate", 'if fields != {"src": self.media_url, "type": "video/mp4"}:', "if False:",
     PLAYER + "test_wrong_source"),
    ("html_gate", "if self.cells != self.columns:", "if False:", PLAYER + "test_ragged_row"),
    ("html_gate", "if not self.scrolling_table():", "if False:", PLAYER + "test_table_wrapper"),
    ("samples_gate", "if zlib.crc32(content[pos + 4:end]) != struct.unpack_from(\">I\", content, end)[0]:",
     "if False:", SAMPLES + "test_utility_png_crcs"),
    ("samples_gate", 'if canonical(receipt["outputs"]) != canonical(outputs):',
     "if False:", CLEANER + "test_receipt"),
    ("samples_gate", 'if not re.fullmatch("[0-9a-f]{64}", row[4]):',
     "if False:", CLEANER + "test_quarantine_hmac"),
    ("samples_gate", "if [row[:4] for row in quarantine[1:]] != diagnostics:",
     "if False:", CLEANER + "test_quarantine_diagnostics"),
    ("samples_gate", "if sheets[title] != cells:", "if False:", CLEANER + "test_workbook_matches_csv"),
    ("bridge_sample", "if not (inbox == delivered + superseded == sum(states.values()) == 5 and delivered == 4):",
     "if False:", BRIDGE + "test_conservation"),
    ("bridge_sample", 'ledger["recovered_leases"] != 1', "False", BRIDGE + "test_crash"),
    ("bridge_sample", 'if ledger["dlq_receipt_sha256"] != dlq_digest:', "if False:", BRIDGE + "test_dlq_binding"),
    ("bridge_sample", 'replay["event_seq"] != inspected["event_seq"]', "False", BRIDGE + "test_replay"),
    ("report_sample", 'if counts != [b"8"]:', "if False:", REPORT + "test_pdf_count"),
    ("report_sample", 'if receipt["artifacts"] != actual:', "if False:", REPORT + "test_receipt"),
    ("report_sample", 'if sheet.get(f"{col}{row}") != expected:', "if False:", REPORT + "test_xlsx_headline"),
    ("report_sample", "verify_png(png, 1650, 1275, sha256(png).hexdigest())", "pass", REPORT + "test_preview_crc"),
    ("qa_sample", 'or receipt["contract_raw_sha256"] != sha256(source).hexdigest()',
     "or False", QA + "test_contract_binding"),
    ("qa_sample", 'if receipt["report_sha256"] != sha256(blobs["report.json"]).hexdigest():',
     "if False:", QA + "test_report_digest"),
    ("qa_sample", 'if receipt["summary_md_sha256"] != sha256(blobs["summary.md"]).hexdigest():',
     "if False:", QA + "test_summary_digest"),
    ("qa_sample", 'if report["verdict"] != "FAIL" or receipt["exit_code"] != 1:',
     "if False:", QA + "test_quality_verdict"),
    ("qa_sample", 'if any(lines.count(f"| {k} | {v} |") != 1 for k, v in (fields | counts).items()):',
     "if False:", QA + "test_markdown_counts"),
    ("qa_sample", 'if lines.count("| " + " | ".join(map(str, drift_row)) + " |") != 1:',
     "if False:", QA + "test_markdown_detail"),
    ("verify_site", 'if slug == "executive-reporting-engine":', "if False:", SAMPLES + "test_board_preview"),
    ("html_gate", "if page.slug and page.tables != 1:", "if False:", SAMPLES + "test_missing_utility_table"),
    ("html_gate", "if declared != tuple(map(str, actual)):", "if False:", INTRINSIC + "test_diagrams"),
    ("html_gate", 'if fields.get("tabindex") != "0":', "if False:", INTRINSIC + "test_scroll_focus"),
    ("layout_gate", 'require(style, ("figure img",), padding="0", border="0")', "pass",
     INTRINSIC + "test_image_box"),
    ("layout_gate", "if not 0 < wrap < width:", "if False:", LAYOUT + "test_wrapper_overflow"),
    ("layout_gate", "if count != expected:", "if False:", LAYOUT + "test_mobile_columns"),
    ("layout_gate", 'require(style, ("pre", "code", ".table-scroll"), max_width="100%", overflow_x="auto")',
     'require(style, ("pre", "code", ".table-scroll"), max_width="100%")', LAYOUT + "test_horizontal_scroll"),
    ("layout_gate", "if worst < minimum:", "if False:", LAYOUT + "test_text_contrast"),
    ("http_range_gate", 'if reply.getheader("Content-Range") != interval:', "if False:", HTTP + "test_content_range"),
    ("http_range_gate", 'check_prefix(body, record["web_frames"])', "pass", HTTP + "test_late_moov"),
    ("http_range_gate", 'self.reply(416, b"", mime, True, f"bytes */{total}")',
     'self.reply(200, b"", mime, True, f"bytes */{total}")', HTTP + "test_unsatisfiable"),
    ("http_range_gate", "if body != missing:", "if False:", HTTP + "test_traversal_body"),
    ("docs_gate", "screen(decoded, name)", "pass", DOCS + "test_prohibited_copy"),
    ("docs_gate", "if INERT.search(decoded):", "if False:", DOCS + "test_unsafe_uri"),
    ("docs_gate", "if text.splitlines().count(row) != 1:", "if False:", DOCS + "test_site_digest"),
    ("docs_gate", "if entries != expected:", "if False:", DOCS + "test_releases"),
    ("verify_site", "        *U6_BOUNDARIES,", "", COPY + "test_bridge_boundaries"),
    ("docs_gate", ", *U6_BOUNDARIES)", ")", COPY + "test_bridge_claims"),
    ("verify_site", "screen(unescape(raw), name)", "pass", COPY + "test_u8_raw"),
    ("verify_site", "check_u6_forbidden(text, path)", "pass",
     COPY + "test_bridge_rejects_appended_loopback_alternatives"),
    ("verify_site", "check_u6_forbidden(unescape(raw), name)", "pass",
     COPY + "test_bridge_rejects_appended_loopback_alternatives"),
    ("docs_gate", 'check_u6_forbidden(section, p["slug"])', "pass",
     COPY + "test_bridge_claims_reject_alternatives"),
    ("media_gate", 'if profile == "High":', 'if p["order"] <= 3:',
     MEDIA + "test_transform_follows_source_profile"),
    ("verify_site", 'high_source = p["release_mp4_profile"] == "High"',
     'high_source = p["order"] <= 3', COPY + "test_u8_walkthrough_links_and_provenance"),
    ("registry", "n in (6, 8)", "n in (6, 7, 8)", REGISTRY + "test_version_policy"),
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
        for name in ("README.md", "LICENSE"):
            shutil.copyfile(ROOT / name, base / name)
        for name in ("data", "scripts", "site", "tests", "docs", ".github"):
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
