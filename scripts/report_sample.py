"""Generate the released board pack locally and check its public preview offline."""
from hashlib import sha256
from pathlib import Path
import re
import sys


PACK = ("executive-pack.pdf", "executive-pack.xlsx", "summary.json", "receipt.json")
PREVIEW = "executive-pack-page1.png"
TITLES = ("Executive Summary", "Segment Variance", "Region Variance", "Account Detail")


def prepare_report(src: Path) -> dict[str, bytes]:
    """Run the release's own policy-bound build and verification in a temporary export."""
    from build_flagship_samples import run
    if not src.resolve().is_relative_to("/tmp"):
        raise ValueError("demo requires a temporary export")

    run(src, sys.executable, "-I", "-B", "-c", """
import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from scripts.demo import run_demo

_, after = run_demo(Path.cwd())
verified = after["verification"]
if not verified["policy_bound"] or verified["artifacts_verified"] != 3 or verified["pdf_pages"] != 8:
    raise ValueError("release verification did not confirm the quarterly pack")
""")
    pack = src / "pack"
    if {p.name for p in pack.iterdir()} != set(PACK):
        raise ValueError("unexpected board pack inventory")
    run(src, "pdftoppm", "-png", "-r", "150", "-f", "1", "-l", "1", "-singlefile",
        pack / "executive-pack.pdf", Path(PREVIEW).stem)
    files = {name: (pack / name).read_bytes() for name in PACK}
    files[PREVIEW] = (src / PREVIEW).read_bytes()
    return files


def check_pdf(pdf):
    """Check the flat page tree and letter-landscape page objects of this PDF writer."""
    if not pdf.startswith(b"%PDF-1.4\n") or not pdf.endswith(b"\n%%EOF\n"):
        raise ValueError("board PDF header or EOF mismatch")
    counts = re.findall(rb"/Type /Pages /Count ([0-9]+)\b", pdf)
    if counts != [b"8"]:
        raise ValueError("board PDF page count mismatch")
    pages = re.findall(rb"(\d+) 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox \[0 0 792 612\]", pdf)
    kids = b" ".join(page + b" 0 R" for page in pages)
    if len(set(pages)) != 8 or len(pages) != 8 or b"/Kids [" + kids + b"]" not in pdf:
        raise ValueError("incorrect PDF page objects")


def scaled(value, digits):
    if type(value) is not int or abs(value) > 900_719_925_474_099:
        raise ValueError("invalid scaled integer in board summary")
    whole, fraction = divmod(abs(value), 10 ** digits)
    return ("-" if value < 0 else "") + f"{whole}.{fraction:0{digits}d}"


def check_line(sheet, row, line, keys):
    """Compare the generated decimal strings directly, without a binary64 round trip."""
    actual = line["current_actual_cents"]
    values = [*keys, line["polarity"], scaled(actual, 2)]
    for field, comparison in (("prior_actual_cents", "vs_prior"), ("current_budget_cents", "vs_budget")):
        baseline, change = line[field], line[comparison]
        if actual - baseline != change["delta_cents"]:
            raise ValueError("board variance does not reconcile")
        rate = change["delta_bps"]
        values.extend((scaled(baseline, 2), scaled(change["delta_cents"], 2),
                       "N/A" if rate is None else scaled(rate, 4), change["direction"]))
    values.append("YES" if line["vs_budget"]["material_alert"] else "NO")
    for col, expected in zip("ABCDEFGHIJKLMN", values):
        if sheet.get(f"{col}{row}") != expected:
            raise ValueError(f"board worksheet disagrees with summary at {col}{row}")


def report_preview(blobs):
    from samples_gate import money, parse_json, verify_png, workbook

    receipt = parse_json(blobs["receipt.json"])
    actual = {name: {"bytes": len(blobs[name]), "sha256": sha256(blobs[name]).hexdigest()}
              for name in PACK[:3]}
    if receipt["artifacts"] != actual:
        raise ValueError("board receipt mismatch")
    check_pdf(blobs["executive-pack.pdf"])
    png = blobs[PREVIEW]
    # The sample manifest binds this derivative separately from the four-file pack.
    verify_png(png, 1650, 1275, sha256(png).hexdigest())
    sheets = workbook(blobs["executive-pack.xlsx"], TITLES)
    summary = parse_json(blobs["summary.json"])
    headline = sheets["Executive Summary"]
    if (summary["currency"] != "USD" or summary["current_period"] != "2026-Q4"
            or headline["B3"] != summary["currency"] or headline["B5"] != summary["current_period"]
            or headline["B7"] != summary["policy_sha256"]
            or receipt["counts"]["material_variance_alerts"] != len(summary["material_variances"])):
        raise ValueError("wrong board report metadata")

    labels = {"gross_revenue": "Gross Revenue", "contra_revenue": "Contra Revenue",
              "net_revenue": "Net Revenue", "cogs": "Cost of Goods Sold", "gross_profit": "Gross Profit",
              "operating_expense": "Operating Expense", "operating_income": "Operating Income"}
    lines = summary["headline"]["lines"]
    if [line["code"] for line in lines] != list(labels):
        raise ValueError("unexpected board headline")
    rows = []
    for row, line in enumerate(lines, 9):
        code = line["code"]
        check_line(headline, row, line, (code, labels[code]))
        change = line["vs_budget"]
        rows.append((labels[code], money(line["current_actual_cents"]), money(line["current_budget_cents"]),
                     money(change["delta_cents"], signed=True), change["direction"].capitalize()))

    for dimension in ("segment", "region"):
        sheet = sheets[dimension.title() + " Variance"]
        row = 2
        for group in summary["by_" + dimension]:
            for line in group["lines"]:
                code = line["code"]
                check_line(sheet, row, line, (group[dimension], code, labels[code]))
                row += 1
        if row != 23:
            raise ValueError("incomplete board variance rows")
    if len(summary["by_account"]) != 10:
        raise ValueError("incomplete board accounts")
    for row, line in enumerate(summary["by_account"], 2):
        keys = (line["account_code"], line["label"], line["category"])
        check_line(sheets["Account Detail"], row, line, keys)
    return "2026-Q4 · Profit and loss", ("Line", "Actual", "Budget", "Variance", "Impact"), rows
