"""Editorial material indexed by project. Release facts and measurements live in the registry."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Study:
    name: str
    lead: str
    scope: str
    scenes: tuple[str, str, str, str, str]
    boundaries: tuple[str, ...]
    reproduce: str


TWO_PASS = (
    "Under trusted-parent and stable-input assumptions, two-pass verification detects tested "
    "metadata, closed-inventory, and byte changes between passes, including 4 ms coarse-clock "
    "simulations. Files can still change outside those checks. The verifier takes no atomic "
    "multi-file filesystem snapshot and offers no universal kernel guarantee."
)

STUDIES = {
    "reconciliation-engine": Study(
        "Reconciliation Engine",
        "Find differences between two CSV ledgers. The engine matches rows in memory using "
        "USD integer cents and writes the results to an XLSX workbook.",
        "A matching grand total can hide individual discrepancies. The engine groups records "
        "by declared keys, compares the amounts and records coverage alongside the outcomes. "
        "A manifest ties the export to the exact bytes of both inputs.",
        ("Identify the two source ledgers.", "Choose the key and amount columns.",
         "Compare the rows in cents.", "Trace exceptions back to the source rows.",
         "Check the workbook against its manifest."),
        ("The write-only XLSX export uses openpyxl==3.1.5. A shared sheet limits the workbook "
         "to 1,048,575 source rows across both files after the header. The benchmark used "
         "100,000 rows per side. The matching step holds both ledgers in memory.",
         "Reordering rows or columns preserves matching outcomes. The original input hashes "
         "can change, and the engine makes no promise of identical XLSX archive bytes."),
        'bash scripts/setup.sh\nrepo="$PWD"\ncd ..\n"$repo/.venv/bin/python" -I -B "$repo/tests/verify_installed.py" "$repo/tests/fixtures/synthetic"',
    ),
    "invoice-extraction-pipeline": Study(
        "Invoice Extraction Pipeline",
        "Check invoice totals against the source and route exceptions to a reviewer. The parser "
        "accepts the documented USD text format and two single-page text-PDF layouts.",
        "Scans, encrypted PDFs and unsupported layouts go to human review. During local replay "
        "the pipeline checks proposed fields against independent source evidence before it "
        "recomputes the amounts. Reviewers can use a local SQLite queue.",
        ("Inspect the synthetic invoices.", "Extract fields from supported inputs.",
         "Compare proposed fields with the source.", "Recompute subtotal, tax and total.",
         "Follow both routes in the batch manifest."),
        ("Tax rounds at the subtotal with SUBTOTAL_HALF_UP or on each line with PER_LINE_HALF_UP. "
         "The offline bootstrap uses vendored pypdf==6.21.4.",
         "The 800 pass / 400 review split describes synthetic fixture composition. "
         "It measures neither OCR nor LLM accuracy. Each timing covers one fresh CLI process "
         "with normal OS file caches."),
        "python3.13 -I -B scripts/bootstrap.py\n.venv/bin/python -I -B scripts/verify_mutations.py",
    ),
    "ops-pipeline-dashboard": Study(
        "Ops Pipeline Dashboard",
        "Reconcile orders, prices, inventory and returns in SQLite. A batch receipt keeps "
        "a replay of the same four feeds from counting the orders twice.",
        "The runner checks the four feed hashes against a manifest. One transaction records "
        "the facts and receipt together. A read-only report supplies the published dashboard.",
        ("Inspect the four inputs.", "Check their manifest hashes.",
         "Commit the batch in SQLite.", "Replay the same batch and compare receipts.",
         "Filter the exported evidence rows."),
        ("Client-side filters narrow evidence rows while headline KPIs and the chart retain "
         "full dataset totals. The published snapshot reads exported data and has no "
         "connection to a running warehouse.",),
        "python3.13 -I -B scripts/architecture.py --check\npython3.13 -I -B scripts/build_wheel.py --verify",
    ),
    "zero-trust-mcp": Study(
        "Zero-Trust MCP",
        "Two fixed read-only tools, list_orders and region_totals, query a local SQLite "
        "rollback-journal snapshot. The connector accepts only those operations.",
        "An AI host can request individual orders or a regional sum without writing SQL. "
        "The connector checks the request against dataset policy, runs a bounded query and "
        "records the decision before replying.",
        ("Inspect the local snapshot.", "Discover the two tools over stdio.",
         "List the permitted orders.", "Compare a regional sum with a denied request.",
         "Check the audit history against a retained checkpoint."),
        ("The per-process rate limit is 60/10s (60 tool calls per 10 seconds). The connector "
         "does no natural-language SQL generation. The downstream AI host remains responsible "
         "for user authorization and for handling returned data.",
         "Detecting a rewritten audit history depends on an independent custodian keeping "
         "a trusted out-of-band checkpoint. The local log alone cannot establish that history."),
        "python3.13 -I -B scripts/verify_candidate.py",
    ),
    "data-cleaner-scrambler": Study(
        "Data Cleaner & Scrambler",
        "Check a CSV or worksheet against a policy, quarantine rejected rows and apply "
        "policy-scoped pseudonymization to selected fields.",
        "The cleaner validates cells and groups duplicate keys. The scrambler applies keyed "
        "rules to accepted rows, checks the results again and publishes a receipt. Unruled "
        "columns pass through. Pseudonyms remain linkable within a shared domain and namespace.",
        ("Read the input policy.", "Check the source table.", "Separate rejected rows.",
         "Apply the selected scrambling rules.", "Verify the published receipt."),
        ("Date intervals stay exact between dates sharing the same derived entity offset. "
         "Cross-entity intervals can shift. The policy determines which identifying values remain.",
         "Clean mode keeps the original row as a raw JSON array in quarantine. Scramble mode "
         "uses HMAC-only quarantine for row contents. Protect clean-mode outputs accordingly."),
        "python3.13 -I -B scripts/verify_candidate.py",
    ),
    "webhook-sync-bridge": Study(
        "Webhook Sync Bridge",
        "SQLite queues signed events for retry. After a post-POST worker crash, preventing a duplicate target side effect requires "
        "the target receiver to persist and honor Idempotency-Key atomically with the effect.",
        "A signed webhook and a polling job can report the same change. The bridge checks "
        "signatures before parsing, records events in SQLite and retries delivery in causal "
        "order. A worker can lose its connection after the receiver has applied a change.",
        ("Check a signed webhook.", "Compare it with the signed polling page.",
         "Inspect the inbox and entity watermark.", "Trace a retry with the same key.",
         "Reconcile delivery history and dead letters."),
        ("Delivery attempts are at least once. A fencing token protects local settlement. "
         "Only the target can recognize an already applied request after a lost response. "
         "The local store requires SQLite 3.37.0 or newer.",),
        "python3.13 -I -B scripts/verify_candidate.py",
    ),
    "executive-reporting-engine": Study(
        "Executive Reporting Engine",
        "Reconcile a ledger with its budget and trace variances across a board report. "
        "One calculation supplies the JSON summary, XLSX workbook and PDF.",
        "A reporting policy fixes the period and account mappings. The engine checks that "
        "the totals agree across accounts, segments and regions, then reads back the "
        "workbook and PDF before publication.",
        ("Inspect ledger and budget inputs.", "Apply the reporting cutoff.",
         "Trace the profit and loss calculation.", "Compare the workbook and PDF.",
         "Verify the four files together."),
        ("exec_report computes in exact integer cents (0 floats). It bounds values to "
         "±900,719,925,474,099 cents within the 53-bit binary64 integer-cent domain. "
         "Spreadsheet applications store most decimal fractions approximately in IEEE-754 "
         "binary64 and display them rounded to 2 decimal places.",
         r"Non-ASCII PDF text appears as visible \uXXXX escapes.", TWO_PASS),
        "python3.13 -I -B scripts/verify_candidate.py",
    ),
    "data-qa-harness": Study(
        "Data QA Harness",
        "Catch missing keys, inconsistent totals and distribution changes before a batch "
        "moves downstream. The harness checks related CSV tables against a contract and baseline.",
        "The contract defines field types, keys and equations across tables. For drift, "
        "the harness compares a candidate batch with a frozen reference. Statistical drift "
        "flags configured baseline differences and cannot prove business harm.",
        ("Read the contract and table bindings.", "Check keys and cross-table totals.",
         "Save a reference baseline.", "Inspect differences in the next batch.",
         "Check the bundle and read the quality verdict separately."),
        ("The harness uses 10 lower order-statistic quantiles (p10..p90 plus p95). For "
         "each percentile q it reads the sorted value at the 0-indexed position (q * (n - 1)) // 100.",
         "A verify-bundle artifact-integrity pass returns rc=0 even on a consistent FAIL "
         "bundle. The dataset quality verdict inside the bundle can still block release.",
         TWO_PASS),
        "python3.13 -I -B scripts/verify_candidate.py",
    ),
}

# Additional operational detail belongs to the case studies, never the index cards.
ENGINEERING = {
    "reconciliation-engine": (
        ("Choosing a pairing rule",
         "The default key is txn_id. A duplicate complete ID in either ledger fails validation. "
         "For a composite (account, ref) key, the engine compares the two values as an ordered "
         "tuple. If either side repeats that tuple, every row with that key on both sides goes "
         "into quarantine. Pairing by position would hide the ambiguity."),
        ("What a difference means",
         "For a priced pair the engine subtracts right from left in integer cents. A nonzero "
         "difference at or below the configured tolerance in magnitude gets a within-tolerance "
         "label. Its full signed difference still contributes to the ledger balance. With a "
         "63-cent tolerance, TX-102 would still contribute +$0.63."),
        ("Missing amounts and coverage",
         "A literal $0.00 is a known amount. A missing amount leaves a partial subtotal and a "
         "count of usable rows. The full total and net difference then stay blank in the workbook "
         "and null in JSON. Priced rows still count toward the known subtotal even in quarantine."),
    ),
    "invoice-extraction-pipeline": (
        ("How a proposal earns a pass",
         "The local reader parses pipe-delimited UTF-8 text or positioned text in a labeled or "
         "two-column PDF. The batch can also replay a proposed extraction. It checks the exact "
         "field names and types, the original invoice SHA-256, and the ordered items and totals "
         "against an independent reading of the source. Invented fields fail this check even "
         "when their amounts add up."),
        ("A one-cent rounding decision",
         "Take two five-cent items taxed at 10%. SUBTOTAL_HALF_UP rounds once on ten cents, "
         "giving one cent of tax. PER_LINE_HALF_UP rounds each half-cent up before addition, "
         "giving two cents. The validator follows the invoice’s declared method. An arithmetic "
         "pass leaves purchasing approval and payment to the operator."),
        ("What happens after review",
         "The append-only SQLite review history binds each note and decision to a "
         "source_document_id and a content hash. A terminal decision requires a reason. "
         "Submitting identical bytes preserves that decision. A revised invoice under the "
         "same ID has a new content hash and gets a fresh decision without rewriting the old one."),
    ),
    "ops-pipeline-dashboard": (
        ("What survives a retry",
         "The runner captures orders, prices, inventory and returns, and checks each feed "
         "against its manifest. One atomic SQLite transaction commits the facts and batch "
         "receipt. An identical replay returns the existing receipt without counting any "
         "order twice. Conflicting content under the same batch ID fails admission."),
        ("When a return counts",
         "Gross order value uses the recorded sale prices. The report groups all returns for "
         "each order before deducting any value. A cumulative over-return or an unknown order "
         "withholds the entire deduction for that order. The facts remain visible, so a later "
         "return can reverse earlier recognition and a late order can resolve an exception."),
        ("From gross to net",
         "Net order value subtracts only recognized returns at the original sale prices. "
         "Catalog discrepancies generate alerts without repricing sales. Return records change "
         "neither the physical inventory observations nor the amount of cash transferred."),
    ),
    "zero-trust-mcp": (
        ("Admit the schema before reading",
         "A closed schema check and the read share one transaction. An unexpected column such "
         "as currency blocks admission. The SQLite authorizer restricts reads to four public "
         "columns of main.orders (order_id, region, amount_cents and note) and denies SQL "
         "functions. Python groups the rows and sums integer cents. Private email and the "
         "contacts table stay outside the projection."),
        ("Bound the work and the reply",
         "The query has a VM step budget with a progress check every 100 instructions, a "
         "100-callback budget and a one-second deadline. The connector also caps rows, "
         "input frames at 16 KiB and replies at 256 KiB. A note can contain text that looks "
         "like an instruction. The downstream host must treat that text as data."),
        ("A decision before a reply",
         "The writer appends each allow or deny decision to events.jsonl, links it to the "
         "previous digest and calls fsync before replying. A sync error stops service. "
         "Durability depends on storage honoring fsync. Under an exclusive lock, torn-tail "
         "recovery checks the complete prefix and retained checkpoint before discarding a "
         "short unfinished fragment. A malformed complete line or a fork blocks recovery."),
    ),
}

SAMPLE_NOTES = {
    "reconciliation-engine": (
        "Follow TX-102 from L2 and R2 in Source rows to Outcomes. Its +$0.63 combines with "
        "the left-only $16.05 and right-only $9.90 to give +$6.78. A dash marks an absent "
        "counterpart. The net effect column includes those one-sided amounts even though "
        "their pair difference is blank.",
        "The released exporter wrote this workbook with its metadata clock set to the release "
        "commit time. The manifest.json file binds both original CSV inputs and the finalized "
        "workbook by SHA-256. Compare the downloaded bytes before opening and resaving the file.",
    ),
    "invoice-extraction-pipeline": (
        "The two PDFs and the tax example pass. In the fourth document, $60.25 and $39.75 "
        "sum to $100.00 against a printed subtotal of $101.00. The missing tax and total "
        "declarations also appear in its human_review diagnostics. A dash means the batch "
        "could not compute that field.",
        "The manifest records all four source hashes. Download the labeled PDF and mismatch "
        "text below to check one example from each route. The download names use hyphens "
        "where the original fixture names use underscores.",
    ),
    "ops-pipeline-dashboard": (
        "O-001 and O-002 account for all three recognized return units. O-003 claims two "
        "against one sold. O-404 has no corresponding order. Both stay in the exception "
        "report. Deducting $26.00 from $42.00 leaves $16.00 net.",
        "These downloads cover the initial demo-001 batch. The second screenshot shows the "
        "warehouse after additional evidence arrived. Replaying demo-001 alone leaves its "
        "receipt and reconciliation report unchanged.",
    ),
    "zero-trust-mcp": (
        "The drifted snapshot returned request_denied, with zero rows and zero private fields "
        "disclosed. Its denial event has its own chain. On the admitted snapshot, list_orders "
        "returned two southern IDs. A separate region_totals call covered both regions in the "
        "1,000–2,000 cent range. The JSON-escaped note in the sample illustrates untrusted input.",
        "The interruption test used a separate nine-entry checkpoint on the admitted ledger. "
        "Recovery removed a 19-byte fragment. Five more turns produced four replies and a "
        "silent cancellation, extending that ledger to 14 entries. The audit counts include "
        "its earlier decisions. The export binds the event chain, while the replay report "
        "records the reply digest separately.",
    ),
}

EVIDENCE_TEXT = {
    "ops-pipeline-dashboard": (
        "Three orders, five units and $42.00 gross with two price alerts, three inventory alerts and two return exceptions.",
        "Four orders, seven units and $62.00 gross with a price mismatch and one excessive return still open.",
    ),
    "zero-trust-mcp": (
        "Schema drift denies the call with zero rows or private fields disclosed. A separate interrupted log has a 19-byte tail.",
        "The admitted summary covers twelve orders totaling 17,750 cents. Recovery and replay advance the checkpoint from 9 to 14.",
    ),
}
