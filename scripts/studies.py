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

U8_TERMINOLOGY_NOTE = (
    "Terminology correction: The original recording says “nearest-rank quantiles.” "
    "The released algorithm uses lower order-statistic selection at zero-based index "
    "(q * (n - 1)) // 100. The on-screen label is inaccurate; this clarification does "
    "not change the algorithm or its recorded outputs."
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
         "The local store requires SQLite 3.37.0 or newer.",
         "The released bridge restricts poll and delivery HTTP URLs to loopback peers "
         "(127.0.0.1, localhost or ::1).",
         "Detecting privileged SQLite database rewrites requires external retention of both "
         "hash-chain heads and the delivery policy.",
         "Causal delivery creates per-entity head-of-line blocking. Newer events for an entity "
         "wait behind an unfinished or dead-lettered predecessor until recovery or operator "
         "replay settles it."),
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
    "data-cleaner-scrambler": (
        ("Decide which rows can leave",
         "A closed JSON policy sets column types, normalization, key fields and cross-field "
         "predicates. The reader rejects XML controls and formula prefixes in text (=, +, -, @, "
         "tab or CR). Decimal predicates use 64-digit precision. An order must balance to the "
         "cent and ship on or after its order date. If otherwise valid rows share the same "
         "normalized composite primary key (order_id, line), every colliding row goes to "
         "quarantine. File order cannot decide which one to keep."),
        ("Preserve the shipping interval",
         "The policy separates HMAC-SHA256 uses by purpose. The pseudonym_id rule derives "
         "repeatable IDs. The date_shift rule uses rejection sampling to choose an offset for "
         "the customer and applies it to both dates. A two-day shipment still takes two days. "
         "Comparing shipment dates across customers can give a different ordering."),
        ("Read and publish bounded files",
         "The standard-library XLSX reader caps expansion at 200:1 for members over 64 KiB "
         "and XML depth at 32. It rejects <!DOCTYPE declarations, an enabled date1904 epoch "
         "and merged cells. On Linux, renameat2(RENAME_NOREPLACE) publishes the directory "
         "atomically without replacing an existing destination. The closed-directory "
         "verify-receipt check rejects missing or extra files and verifies the output hashes."),
    ),
    "webhook-sync-bridge": (
        ("One order, two ways in",
         "Raw-byte HMAC verification happens before JSON parsing. The keyring accepts active "
         "and retiring keys during rotation. When push and poll feeds share a configured "
         "ordering namespace and comparable monotonic sequence numbers, entity watermarks "
         "prevent an older version from displacing a newer one. For each page of a "
         "multi-page poll, one SQLite transaction commits events, audit entries and the cursor. "
         "An interrupted poll can resume at the last committed page."),
        ("Which worker can settle a delivery?",
         "Every lease gets a fresh random fencing token. Settlement checks the owner, attempt "
         "and token against the current lease. A stale worker cannot settle a replacement "
         "worker’s attempt. The delivery audit sequence increases monotonically. A retry "
         "after a lost response keeps the original Idempotency-Key."),
        ("Inspect and replay a rejection",
         "A permanent target rejection puts the event in the dead-letter queue (DLQ). An "
         "operator can inspect the response and delivery history, correct the target and "
         "request replay. Separate hash-chained admission and delivery ledgers retain the "
         "decisions and state transitions. The verify-ledger result includes both chain heads."),
    ),
    "executive-reporting-engine": (
        ("Follow a dollar through the P&L",
         "The engine groups integer cents by account, segment and region, then reconciles "
         "each view to the same headline. For Q4, subtracting $4,745.00 of contra revenue "
         "from $446,750.00 of gross revenue leaves $442,005.00 net. Subtracting cost of goods "
         "sold and operating expense leaves $229,570.00 of operating income."),
        ("Read the sign in context",
         "Variance is actual minus budget. More revenue helps the result, while the extra "
         "$1,650.00 of cost of goods sold hurts it. For the pilot launch, $2,345.00 of "
         "spending against a zero budget has a dollar variance and an N/A percentage."),
        ("Check the reports before release",
         "The writer reads back the four-sheet XLSX workbook and eight-page PDF against "
         "summary.json before atomic publication. The receipt binds all three files by size "
         "and SHA-256. After a transfer, verify-pack checks the four-file directory in two "
         "passes. Keep the inputs stable while it runs."),
    ),
    "data-qa-harness": (
        ("Find the broken order",
         "Primary keys identify rows across the four feeds. Composite foreign keys match "
         "warehouse and order together. The contract can bound child counts per parent and "
         "compare joined fields. For the order balance, grouped sums use exact scaled "
         "integers (0 floats). One order declares 29.00 while its lines add up to 28.00."),
        ("Compare distributions on fixed boundaries",
         "snapshot-baseline profiles the golden feed. For the numeric histogram it takes "
         "distinct p10..p90 cutpoints, then sets each next bucket’s start one scaled unit higher. "
         "Using bisect_right on those starts keeps values <= cutpoint in the lower bucket. "
         "The additional p95 describes the upper tail. The candidate uses the same boundaries."),
        ("Decide whether the batch can move",
         "check-regression measures categorical and numeric total variation distance (TVD), "
         "null spikes, median shifts and missing keys in integer basis points. One basis point "
         "is 0.01 percentage point. A failed rule blocks this batch. The runner atomically "
         "publishes the FAIL bundle before returning exit code 1, leaving the evidence available "
         "for a separate two-pass integrity check."),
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
    "data-cleaner-scrambler": (
        "The first accepted order keeps its two-day shipping interval. Source row 13 fails "
        "the subtotal plus fee check. Open Quarantine in the workbook or the five-column CSV "
        "to see each reason and row HMAC. Only clean mode includes the raw JSON array, "
        "which begins with the character “[”.",
        "The sample uses a reproducible synthetic key. The local build runs verify-receipt "
        "with that key before discarding it. The public files let you compare hashes and cells. "
        "This 20-row example is separate from the 5,000-row stress oracle and the 50,000-row benchmark.",
    ),
    "webhook-sync-bridge": (
        "Trace order:poison from the HTTP 422 rejection to the operator’s replay. A different "
        "event, order:crash, reached the receiver before the worker stopped. The replacement "
        "reused the same key after the lease expired. The demo receiver recognized the retry.",
        "The downloadable receipts capture the released demo’s results. The sample builder "
        "supplies repeatable lease nonces so the delivery chain can be reproduced. In v1.0.1 "
        "the SVG clearance check uses zero floats and requires at least 8 px. The 5,000-event "
        "measurements below come from the earlier release.",
    ),
    "executive-reporting-engine": (
        "The board pack covers nine Q3 entries, eleven Q4 entries and ten budget targets. "
        "Operating income beat budget by $3,870.00. The 46 material alerts span reporting "
        "levels, so a single variance can appear in several views.",
        "Compare the seven headline lines with Executive Summary in the workbook and the "
        "first page of the PDF. The PNG below is a 150 dpi rendering of page 1. Keep it "
        "outside the four-file pack when running verify-pack.",
    ),
    "data-qa-harness": (
        "Each table drops from 12 rows to 11. Missing order keys reach 833 basis points. "
        "More customers lack postal codes and the payment mix shifts. The order total median "
        "moves from 18.00 to 32.00. The table shows the measurements for the failed rules.",
        "The report, Markdown summary and receipt form the three-file regression bundle. "
        "The fourth download is its contract. The release demo ran verify-bundle with the "
        "golden baseline and returned 0. All six failed rules remain in the report.",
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
    "data-cleaner-scrambler": (
        "Twelve customer rows and twenty orders include an invalid date, a formula prefix and a row of the wrong width.",
        "Nine customers and sixteen orders pass. Three customers and four orders enter quarantine with row HMACs.",
    ),
    "webhook-sync-bridge": (
        "Billing and order webhooks overlap a signed poll. Delivery encounters HTTP 503, HTTP 422 and a worker crash.",
        "Four deliveries and one superseded event account for all five inbox events after lease recovery and DLQ replay.",
    ),
    "executive-reporting-engine": (
        "Nine Q3 entries, eleven Q4 entries and ten targets include a pilot launch with a zero budget.",
        "The Q4 report shows $442,005 net revenue and $229,570 operating income, $3,870 above budget.",
    ),
    "data-qa-harness": (
        "Each of four warehouse tables falls from twelve rows to eleven as postal codes go missing and payments shift.",
        "The candidate fails six rules with zero warnings, including an order imbalance and five drift findings.",
    ),
}
