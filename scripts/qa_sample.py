"""Generate the released four-table regression example and check its public evidence."""
from hashlib import sha256
from pathlib import Path
import sys


def prepare_qa(src: Path) -> dict[str, bytes]:
    from build_flagship_samples import run
    if not src.resolve().is_relative_to("/tmp"):
        raise ValueError("demo requires a temporary export")

    # Invoke the release demo's own fixture builder and CLI adapter. Keep the
    # outputs in its private export until their bytes have been read back.
    run(src, sys.executable, "-I", "-B", "-c", """
from pathlib import Path
import sys
sys.path.insert(0, str(Path.cwd()))
from scripts.demo import CONTRACT, make_inputs, _command

feeds = make_inputs(Path("inputs"))
contract = ["--contract", CONTRACT]
_command(["snapshot-baseline", *contract, *feeds["golden"], "--out", "baseline"])
_command(["verify-bundle", *contract, "--bundle-dir", "baseline"])
check = _command(["check-regression", *contract, "--baseline", "baseline",
                  *feeds["candidate"], "--out", "regression"], expected=1)
if check["exit_code"] != 1 or check["verdict"] != "FAIL":
    raise ValueError("unexpected warehouse release verdict")
_command(["verify-bundle", *contract, "--bundle-dir", "regression", "--baseline", "baseline"])
""")
    return {
        "warehouse-release.contract.json": (src / "examples/warehouse_release.contract.json").read_bytes(),
        **{name: (src / "regression" / name).read_bytes() for name in ("report.json", "summary.md", "receipt.json")},
    }


def finding_text(finding):
    """Display the rule's measured drift, which may differ from the table maximum."""
    if finding["code"] == "AGGREGATE_INVARIANT_VIOLATION":
        sample = finding["samples"][0]
        return f'Line balance {sample["left_value"]} vs {sample["right_value"]}'
    metrics = {
        "NULL_DRIFT_EXCEEDED": ("Null increase", "null_increase_bps"),
        "PRIMARY_KEY_CHURN_EXCEEDED": ("Missing keys", "missing_bps"),
        "CATEGORICAL_DRIFT_EXCEEDED": ("Categorical TVD", "categorical_tvd_bps"),
        "NUMERIC_DISTRIBUTION_DRIFT_EXCEEDED": ("Numeric TVD", "numeric_tvd_bps"),
        "NUMERIC_MEDIAN_SHIFT_EXCEEDED": ("Median shift", "median_shift_bps"),
    }
    label, key = metrics[finding["code"]]
    return f'{label} {finding[key]:,} bps'


def qa_preview(blobs):
    from samples_gate import canonical, parse_json

    source = blobs["warehouse-release.contract.json"]
    contract = parse_json(source)
    report = parse_json(blobs["report.json"])
    receipt = parse_json(blobs["receipt.json"])
    summary = blobs["summary.md"].decode("utf-8")
    if (receipt["contract_raw_bytes"] != len(source)
            or receipt["contract_raw_sha256"] != sha256(source).hexdigest()
            or receipt["contract_sha256"] != sha256(canonical(contract) + b"\n").hexdigest()):
        raise ValueError("warehouse contract binding mismatch")
    if receipt["report_sha256"] != sha256(blobs["report.json"]).hexdigest():
        raise ValueError("regression report digest mismatch")
    if receipt["summary_md_sha256"] != sha256(blobs["summary.md"]).hexdigest():
        raise ValueError("regression summary digest mismatch")
    if report["verdict"] != "FAIL" or receipt["exit_code"] != 1:
        raise ValueError("expected dataset FAIL and exit code 1")
    if (report["bundle_type"] != "regression" or contract["suite_id"] != report["suite_id"]
            or any(report[k] != receipt[k] for k in ("suite_id", "verdict", "bundle_type",
                                                     "baseline_sha256", "contract_sha256"))):
        raise ValueError("regression receipt mismatch")

    tables = report["tables"]
    findings = report["findings"]
    names = [t["table_name"] for t in contract["tables"]]
    if (names != ["customers", "orders", "order_items", "shipments"]
            or names != [t["table_name"] for t in tables] or names != [t["table_name"] for t in receipt["inputs"]]
            or any(f["table_name"] not in names for f in findings)):
        raise ValueError("warehouse table names disagree")
    counts = dict(failed_rules=sum(f["severity"] == "fail" for f in findings),
                  warn_rules=sum(f["severity"] == "warn" for f in findings),
                  tables_checked=len(tables), total_rows=sum(t["row_count"] for t in tables))
    if (counts != report["summary_counts"] or any(receipt[key] != n for key, n in counts.items())
            or not counts["failed_rules"] or counts["failed_rules"] + counts["warn_rules"] != len(findings)):
        raise ValueError("regression counts mismatch")

    # Cross-check all suite values, including the canonical contract and baseline digests.
    fields = {k: report[k] for k in ("suite_id", "verdict", "contract_sha256", "baseline_sha256")}
    lines = summary.splitlines()
    if any(lines.count(f"| {k} | {v} |") != 1 for k, v in (fields | counts).items()):
        raise ValueError("Markdown counts or digests disagree")
    for finding in findings:
        detail = (finding["table_name"], finding.get("rule_id", "n/a"), finding["code"],
                  ", ".join(finding["columns"]) or "n/a", finding["severity"], str(finding["count"]))
        if lines.count("| " + " | ".join(detail) + " |") != 1:
            raise ValueError("Markdown finding disagrees with report")
    rows = []
    for table in tables:
        name = table["table_name"]
        drift = table["drift"]
        if drift["candidate_rows"] != table["row_count"]:
            raise ValueError("wrong candidate row count")
        columns = drift["columns"]
        drift_row = (name, drift["status"], drift["baseline_rows"], drift["candidate_rows"],
                     drift["missing_keys_bps"], max(c["null_increase_bps"] for c in columns),
                     max(max(c.get("numeric_tvd_bps", 0), c.get("categorical_tvd_bps", 0)) for c in columns),
                     max(c.get("median_shift_bps", 0) for c in columns))
        if lines.count("| " + " | ".join(map(str, drift_row)) + " |") != 1:
            raise ValueError("Markdown drift disagrees with report")
        details = [finding_text(f) for f in findings if f["table_name"] == name]
        rows.append((name, str(drift["baseline_rows"]), str(table["row_count"]),
                     " · ".join(details) or "No failed rule attributed here"))
    caption = (f'Warehouse regression · {report["verdict"]} · {counts["total_rows"]} rows · '
               f'{counts["failed_rules"]} failed rules · {counts["warn_rules"]} warnings')
    return caption, ("Table", "Golden", "Candidate", "Findings"), rows
