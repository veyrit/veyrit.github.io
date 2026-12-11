"""Verify the frozen outputs and derive the eight public tables from their actual contents."""
from collections import Counter
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
import re
import struct
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile
import zlib

from registry import unique


SAMPLES = {
    "reconciliation-engine": ("example1-left.csv", "example1-right.csv", "reconciliation.xlsx", "manifest.json"),
    "invoice-extraction-pipeline": ("invoice-labeled.pdf", "subtotal-mismatch.txt", "batch-manifest.json"),
    "ops-pipeline-dashboard": ("batch-receipt.json", "reconciliation-report.json"),
    "zero-trust-mcp": ("denied-drift-audit.json", "admitted-session-audit.json"),
    "data-cleaner-scrambler": ("scrambled.csv", "workbook.xlsx", "quarantine.csv", "receipt.json"),
    "webhook-sync-bridge": ("ledger-verification.json", "dlq-inspection-replay.json"),
    "executive-reporting-engine": ("executive-pack.pdf", "executive-pack.xlsx", "summary.json", "receipt.json",
                                   "executive-pack-page1.png"),
    "data-qa-harness": ("warehouse-release.contract.json", "report.json", "summary.md", "receipt.json"),
}
EVIDENCE = {
    "ops-pipeline-dashboard": (1000, 750, (72040, 71540)),
    "zero-trust-mcp": (1200, 900, (1081090, 1081090)),
    "data-cleaner-scrambler": (1000, 750, (750912, 750912)),
    "webhook-sync-bridge": (1000, 750, (2250988, 2250988)),
    "executive-reporting-engine": (1000, 750, (2250988, 2250988)),
    "data-qa-harness": (1000, 750, (2250988, 2250988)),
}


def sample_paths():
    return {f"assets/samples/{slug}/{name}" for slug, names in SAMPLES.items() for name in names} | {
        f"assets/evidence/{slug}/{phase}.png" for slug in EVIDENCE for phase in ("before", "after")
    }


def canonical(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()


def parse_json(content):
    obj = json.loads(content.decode("utf-8"), object_pairs_hook=unique)
    canonical(obj)  # Reject NaN, Infinity and numeric overflow at any depth.
    if not isinstance(obj, dict):
        raise ValueError("expected a JSON object")
    return obj


def verify_png(content, width, height, digest):
    if not content.startswith(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR") or len(content) < 33:
        raise ValueError("missing PNG signature or IHDR")
    if struct.unpack_from(">II", content, 16) != (width, height):
        raise ValueError("PNG dimensions mismatch")
    pos = 8
    saw_data = False
    while pos + 12 <= len(content):
        length, kind = struct.unpack_from(">I4s", content, pos)
        end = pos + 8 + length
        if end + 4 > len(content) or (kind == b"IHDR" and pos != 8):
            raise ValueError("bad PNG chunk")
        if zlib.crc32(content[pos + 4:end]) != struct.unpack_from(">I", content, end)[0]:
            raise ValueError("PNG chunk CRC mismatch")
        pos = end + 4
        saw_data |= kind == b"IDAT"
        if kind == b"IEND":
            if length or pos != len(content) or not saw_data:
                raise ValueError("invalid PNG IEND")
            break
    else:
        raise ValueError("missing PNG IEND")
    if sha256(content).hexdigest() != digest:
        raise ValueError("PNG digest mismatch")


LEDGER_TITLES = ("Summary", "Outcomes", "Source rows", "Diagnostics", "Date comparisons")


def workbook(content, expected_titles=LEDGER_TITLES):
    """Read only the released example's inline-string and numeric OpenXML cells."""
    try:
        with ZipFile(BytesIO(content)) as archive:
            names = archive.namelist()
            if len(set(names)) != len(names) or sum(i.file_size for i in archive.infolist()) > 1_000_000:
                raise ValueError("duplicate or oversized workbook member")
            if "[Content_Types].xml" not in names or "_rels/.rels" not in names:
                raise ValueError("invalid OpenXML package")
            parts = {}
            for name in names:
                data = archive.read(name)
                if b"<!" in data or b"\0" in data or not name.endswith((".xml", ".rels")):
                    raise ValueError("unexpected OpenXML part")
                parts[name] = ET.fromstring(data)
                if parts[name].find(".//{*}f") is not None:
                    raise ValueError("worksheet formula is not permitted")
        rels = {link.get("Id"): link.get("Target") for link in parts["xl/_rels/workbook.xml.rels"]}
        sheets = {}
        for sheet in parts["xl/workbook.xml"].findall("./{*}sheets/{*}sheet"):
            title = sheet.attrib["name"]
            target = rels[sheet.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]]
            xml = parts[target[1:] if target.startswith("/") else "xl/" + target]
            cells = {}
            for cell in xml.findall("./{*}sheetData/{*}row/{*}c"):
                coord = cell.attrib["r"]
                if (coord in cells or cell.get("t", "n") not in ("inlineStr", "n")
                        or cell.find("{*}f") is not None):
                    raise ValueError("unexpected worksheet cell")
                cells[coord] = "".join(cell.itertext())
            if title in sheets:
                raise ValueError("duplicate worksheet")
            sheets[title] = cells
        if tuple(sheets) != expected_titles:
            raise ValueError("wrong workbook sheets")
        return sheets
    except (BadZipFile, KeyError, ET.ParseError, zlib.error, RuntimeError, EOFError) as exc:
        raise ValueError("invalid XLSX workbook") from exc


def money(cents, signed=False):
    if type(cents) is not int:
        raise ValueError("integer cents required")
    sign = "-" if cents < 0 else "+" if signed and cents else ""
    return f"{sign}${abs(cents) // 100:,}.{abs(cents) % 100:02}"


def ledger(blobs):
    doc = parse_json(blobs["manifest.json"])
    book = blobs["reconciliation.xlsx"]
    if doc["workbook"] != {"filename": "reconciliation.xlsx", "sha256": sha256(book).hexdigest()}:
        raise ValueError("workbook binding mismatch")
    csv_rows = {}
    for side in ("left", "right"):
        raw = blobs[f"example1-{side}.csv"]
        if sha256(raw).hexdigest() != doc["inputs"][side]["sha256"]:
            raise ValueError("CSV binding mismatch")
        for i, row in enumerate(csv.DictReader(StringIO(raw.decode("utf-8")), strict=True), 1):
            csv_rows[f"{side[0].upper()}{i}"] = (side, row["txn_id"], row["amount"], row["currency"])
    sheets = workbook(book)
    summary, outcomes, source = (sheets[k] for k in ("Summary", "Outcomes", "Source rows"))
    for i in range(2, 14):
        if str(doc["summary"][summary[f"A{i}"]]) != summary[f"B{i}"]:
            raise ValueError("workbook summary mismatch")
    amounts = {}
    for i in range(2, 8):
        ref = source[f"B{i}"]
        fields = tuple(source[f"{col}{i}"] for col in "ACDE")
        if fields != csv_rows.pop(ref) or fields[3] != "USD" or not re.fullmatch(r"\d+\.\d{2}", fields[2]):
            raise ValueError("worksheet and CSV disagree")
        amounts[ref] = (fields[1], int(fields[2].replace(".", "")))
    if csv_rows or len(doc["outcomes"]) != 4:
        raise ValueError("incomplete reconciliation")
    rows = []
    for i, item in enumerate(doc["outcomes"], 2):
        txn, disposition, left, right, difference, impact, status = (outcomes.get(f"{c}{i}") for c in "ABCDEFG")
        expected = (item["key"][0], item["disposition"], item["left_ref"], item["right_ref"],
                    item["pair_difference_cents"], item["contribution_cents"], item["amount_status"])
        if tuple(None if x is None else str(x) for x in expected) != (
                txn, disposition, left, right, difference, impact, status):
            raise ValueError("workbook outcome mismatch")
        for ref in (left, right):
            if ref and amounts[ref][0] != txn:
                raise ValueError("transaction reference mismatch")
        label = ("Match" if status == "equal" else "Difference") if left and right else (
            "Left only" if left else "Right only")
        rows.append((txn, label, money(amounts[left][1]) if left else "—",
                     money(amounts[right][1]) if right else "—", money(int(impact), True)))
    rows.append(("Total", "Left − right", money(int(summary["B4"])), money(int(summary["B5"])),
                 money(int(summary["B6"]), True)))
    return "Example 1 · Workbook outcomes", ("Transaction", "Outcome", "Left", "Right", "Net effect"), rows


def invoices(blobs):
    doc = parse_json(blobs["batch-manifest.json"])
    recorded = doc.pop("manifest_sha256")
    if sha256(canonical(doc)).hexdigest() != recorded:
        raise ValueError("batch manifest internal digest mismatch")
    if not blobs["invoice-labeled.pdf"].startswith(b"%PDF-"):
        raise ValueError("missing PDF signature")
    bound = set()
    rows = []
    routes = {"arithmetic_checks_passed": "Arithmetic pass", "human_review": "Human review"}
    for item in doc["documents"]:
        name = item["invoice"].replace("_", "-")
        if name in blobs:
            if (sha256(blobs[name]).hexdigest() != item["content_hash"]
                    or len(blobs[name]) != item["size_bytes"]):
                raise ValueError("invoice input binding mismatch")
            bound.add(name)
        r = item["routing"]
        rows.append((item["invoice"], money(r["line_items_sum_cents"]), money(r["declared_subtotal_cents"]),
                     r.get("computed_tax_usd", "—"), r.get("computed_grand_total_usd", "—"), routes[r["route"]]))
    if bound != {"invoice-labeled.pdf", "subtotal-mismatch.txt"} or len(rows) != 4:
        raise ValueError("wrong invoice batch")
    return "Batch manifest · USD arithmetic", ("Source", "Line sum", "Subtotal", "Tax", "Total", "Route"), rows


def operations(blobs):
    report = parse_json(blobs["reconciliation-report.json"])
    receipt = parse_json(blobs["batch-receipt.json"])
    gross, returns = report["kpis"], report["returns"]["kpis"]
    if (receipt["warehouse_counts"]["orders"] != gross["orders"]
            or gross["gross_cents"] - returns["recognized_return_cents"] != returns["net_cents"]
            or gross["units"] - returns["recognized_return_units"] != returns["net_units"]):
        raise ValueError("inconsistent warehouse KPIs")
    rows = [
        ("Orders", f'{gross["orders"]} orders · {gross["units"]} units', money(gross["gross_cents"])),
        ("Recognized returns", f'{returns["recognized_return_units"]} units', money(returns["recognized_return_cents"])),
        ("Net order value", f'{returns["net_units"]} units', money(returns["net_cents"])),
    ]
    for label, group, key in (("Prices", report, "anomalies"), ("Inventory", report["inventory"], "exceptions"),
                              ("Returns", report["returns"], "exception_orders")):
        if group["kpis"][key] != len(group["alerts"]):
            raise ValueError("incorrect exception count")
        details = [f'{a.get("order_id", a.get("sku"))} · {a["code"].lower().replace("_", " ")}'
                   for a in group["alerts"]]
        rows.append((label, f'{len(details)} exceptions', " / ".join(details)))
    return f'Batch {receipt["batch_id"]} · Reconciliation', ("Measure", "Count", "Value or exceptions"), rows


def chain(records):
    previous = "0" * 64
    raw = bytearray()
    for i, event in enumerate(records, 1):
        body = {k: v for k, v in event.items() if k != "sha256"}
        if (event["seq"] != i or event["previous"] != previous
                or event["sha256"] != sha256(canonical(body)).hexdigest()):
            raise ValueError("broken audit chain")
        previous = event["sha256"]
        raw.extend(canonical(event) + b"\n")
    return dict(checkpoint_version=1, sequence=len(records), head=previous, byte_length=len(raw),
                events_sha256=sha256(raw).hexdigest())


def connector(blobs):
    before = parse_json(blobs["denied-drift-audit.json"])
    after = parse_json(blobs["admitted-session-audit.json"])
    denial, session, export = before["denial"], after["session"], after["export"]
    events = export["records"]
    # The isolated drift refusal has its own chain. The interrupted checkpoint
    # in the same study belongs to the admitted ledger's first nine decisions.
    if (chain(before["events"])["sequence"] != 1 or before["events"][0]["decision"] != "deny"
            or denial["decision"] != "deny" or denial["rows_disclosed"] or denial["private_fields_disclosed"]):
        raise ValueError("invalid drift denial")
    if (chain(events) != export["checkpoint"] or after["checkpoint"] != export["checkpoint"]
            or chain(events[:before["checkpoint"]["sequence"]]) != before["checkpoint"]
            or Counter(e["decision"] for e in events) != export["counts"]
            or sha256(canonical(export) + b"\n").hexdigest() != after["export_sha256"]
            or after["replay"]["reply_sha256"] != session["reply_sha256"]):
        raise ValueError("invalid audit export or checkpoint")
    summary = session["summary"]
    rows = [
        ("Schema", f'Unexpected {before["drift"]["added_column"]}', ", ".join(after["preflight"]["public_columns"])),
        ("Result", denial["reason"], f'{session["turns"]} turns · {session["replies"]} replies'),
        (session["tools"][0], f'{denial["rows_disclosed"]} rows', "Order IDs " + ", ".join(map(str, session["order_ids"]))),
        (session["tools"][1], "No summary", f'{summary["total_orders"]} orders · {money(summary["total_amount_cents"])}'),
        ("Audit log", before["events"][0]["decision"],
         f'{export["counts"]["allow"]} allow · {export["counts"]["deny"]} deny across the full log'),
    ]
    return "JSON-RPC · Two snapshot checks", ("Evidence", "Drift denied", "Session admitted"), rows


def cleaner_preview(blobs):
    receipt = parse_json(blobs["receipt.json"])
    if (receipt["mode"] != "scramble" or receipt["key_id"] != "synthetic-demo"
            or not re.fullmatch("[0-9a-f]{64}", receipt["receipt_hmac_sha256"])):
        raise ValueError("unexpected scramble provenance")
    outputs = {name.replace(".", "_"): dict(bytes=len(blobs[name]), sha256=sha256(blobs[name]).hexdigest())
               for name in ("scrambled.csv", "workbook.xlsx", "quarantine.csv")}
    if canonical(receipt["outputs"]) != canonical(outputs):
        raise ValueError("scramble receipt binding mismatch")

    def csv_rows(name, header):
        rows = list(csv.reader(StringIO(blobs[name].decode("utf-8"), newline=""), strict=True))
        if not rows or rows[0] != header.split(",") or any(len(row) != len(rows[0]) for row in rows):
            raise ValueError(f"unexpected {name} columns")
        return rows

    orders = csv_rows("scrambled.csv", "order_id,line,customer_ref,order_date,ship_date,subtotal,fee,total,status,note")
    quarantine = csv_rows("quarantine.csv", "source_row_number,column_name,error_code,message,row_hmac_sha256")
    # Only the release's fixed diagnostics may accompany an HMAC. Free text
    # could disclose rejected cells even if the CSV header stayed unchanged.
    diagnostics = [
        ["5", "order_date", "INVALID_DATE", "Expected a valid date in a permitted format."],
        ["8", "subtotal", "DECIMAL_SCALE_EXCEEDED", "Fractional digits exceed the declared scale."],
        ["13", "predicate:balanced", "CROSS_FIELD_PREDICATE_FAILED", "Row violates a declared cross-field predicate."],
        ["16", "__row__", "ROW_COLUMN_COUNT_MISMATCH", "Record width differs from the schema."],
    ]
    if [row[:4] for row in quarantine[1:]] != diagnostics:
        raise ValueError("unexpected quarantine diagnostics")
    for row in quarantine[1:]:
        if not re.fullmatch("[0-9a-f]{64}", row[4]):
            raise ValueError("missing quarantine HMAC")
    for row in orders[1:]:
        if (not re.fullmatch("O-[0-9A-F]{24}", row[0])
                or not re.fullmatch("C-[0-9A-F]{24}", row[2]) or row[9] not in ("", "WITHHELD")):
            raise ValueError("unexpected order pseudonyms or notes")
    clean, rejected = len(orders) - 1, len(quarantine) - 1
    counts = dict(total_data_rows=clean + rejected, clean_rows=clean, quarantined_rows=rejected)
    if ((clean, rejected) != (16, 4) or canonical(receipt["counts"]) != canonical(counts)
            or receipt["quarantine_counts_by_code"] != Counter(row[2] for row in quarantine[1:])):
        raise ValueError("scramble counts mismatch")

    sheets = workbook(blobs["workbook.xlsx"], ("Scrambled", "Quarantine", "Summary"))
    for title, rows in (("Scrambled", orders), ("Quarantine", quarantine)):
        cells = {f"{chr(65+j)}{i}": value for i, row in enumerate(rows, 1) for j, value in enumerate(row)}
        if sheets[title] != cells:
            raise ValueError(f"{title} sheet disagrees with CSV")
    summary = sheets["Summary"]
    for i, (key, count) in enumerate(counts.items(), 18):
        if (summary[f"A{i}"], summary[f"B{i}"]) != (key, str(count)):
            raise ValueError("scramble summary mismatch")

    rows = [
        ("Orders", f'{receipt["counts"]["total_data_rows"]} input rows',
         f"{clean} accepted · {rejected} quarantined"),
        ("First accepted row", f'{sheets["Scrambled"]["D2"]} → {orders[1][4]}',
         f"{orders[1][5]} + {orders[1][6]} = {orders[1][7]}"),
    ]
    rows.extend((f"Source row {number}", "Whole row" if column == "__row__" else column, message)
                for number, column, _, message, _ in quarantine[1:])
    return "Orders · Shifted dates and rejected rows", ("Record", "Scope", "Outcome"), rows


def preview(slug, blobs):
    from bridge_sample import bridge_preview
    from qa_sample import qa_preview
    from report_sample import report_preview

    try:
        return {"reconciliation-engine": ledger, "invoice-extraction-pipeline": invoices,
                "ops-pipeline-dashboard": operations, "zero-trust-mcp": connector,
                "data-cleaner-scrambler": cleaner_preview, "webhook-sync-bridge": bridge_preview,
                "executive-reporting-engine": report_preview, "data-qa-harness": qa_preview}[slug](blobs)
    except (KeyError, TypeError, IndexError, AttributeError, csv.Error) as exc:
        raise ValueError(f"invalid sample structure for {slug}") from exc


def verify_samples(root, projects):
    path = root / "data/samples_manifest.json"
    if path.is_symlink() or not path.is_file():
        raise ValueError("unsafe sample manifest")
    manifest = parse_json(path.read_bytes())
    if set(manifest) != {"samples"} or not isinstance(manifest["samples"], list) or len(manifest["samples"]) != 26:
        raise ValueError("expected exactly 26 sample records")
    files, records, previews = {}, {}, {}
    entries = iter(manifest["samples"])
    for p in projects:
        slug = p["slug"]
        blobs = {}
        records[slug] = []
        for filename in SAMPLES[slug]:
            record = next(entries)
            name = f"assets/samples/{slug}/{filename}"
            content = (root / "site" / name).read_bytes()
            if not isinstance(record, dict) or record.get("sha256") != sha256(content).hexdigest():
                raise ValueError(f"sample digest mismatch for {name}")
            expected = dict(slug=slug, release_commit=p["release_commit"], filename=filename,
                            bytes=len(content), sha256=record["sha256"])
            if canonical(record) != canonical(expected):
                raise ValueError(f"sample record mismatch for {name}")
            records[slug].append(record)
            files[name] = blobs[filename] = content
        previews[slug] = preview(slug, blobs)
        if slug in EVIDENCE:
            width, height, sizes = EVIDENCE[slug]
            for stage, size in zip(("before", "after"), sizes, strict=True):
                name = f"assets/evidence/{slug}/{stage}.png"
                content = (root / "site" / name).read_bytes()
                if len(content) != size:
                    raise ValueError(f"wrong PNG size at {name}")
                verify_png(content, width, height, p[f"{stage}_png_sha256"])
                files[name] = content
    return files, records, previews
