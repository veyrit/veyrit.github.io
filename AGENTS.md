# Stage 9 · veyrit.github.io

## Working agreement

Work on `main` inside this repository. Keep the eight project repositories
read-only. Use `git --no-optional-locks` for read-only Git queries. Never write
to `~/Videos/`, `~/Pictures/` or `~/Documents/`. Keep private inputs, database
files, wheels, secrets and temporary artifacts out of the index. Keep the Git
identity and `core.hooksPath=.githooks` local to this repository.

Use CPython 3.13 in isolated mode and the standard library for the build and
offline verification. Run commands with this environment.

```sh
export GIT_PAGER=cat PIP_NO_INDEX=1 PYTHONDONTWRITEBYTECODE=1
python3.13 -I -B scripts/build_site.py --check
python3.13 -I -B scripts/verify_site.py
python3.13 -I -B scripts/verify_mutations.py
```

Edit the sources and run `python3.13 -I -B scripts/build_site.py` to regenerate.
Keep the site inventory closed. Every path and fragment must resolve offline.
Use local static assets, accessible navigation and no JavaScript or third-party
asset requests. Check poster and monogram geometry with exact fractions. Keep
text at least 8 px from strokes, borders and viewBox edges and 4 px from other
text. Keep actions pinned to full SHAs and containers pinned by digest.
Only the deployment job can write Pages or request an identity token.

For Slice 1, run the gates with umask `0022` before staging. Export the staged
index to a temporary directory under `/tmp`, run both verifiers there with
umask `0002` and compare digests. Run `.githooks/pre-commit`, inspect the
index and report `git write-tree`. Stop for independent read-only `agy`
Auditor review. No commit, tag, push or deployment is authorized in this slice.

## Five slices

1. **Foundation.** Set up Git, CI and Pages workflows. Lock all eight projects
   in `data/portfolio_registry.json`. Share one responsive zero-JS stylesheet.
   Serve eight static 16:10 posters at `/` without videos. Each initial
   `/case-studies/<slug>/` embeds the released `docs/architecture.svg` copied
   byte-for-byte into `site/assets/diagrams/`. Keep all eight copies in Git
   and verify length and SHA-256 locally. A clean clone with no siblings must
   support `scripts/build_site.py --check`, `scripts/verify_site.py` and
   `scripts/verify_mutations.py`.
2. **Web media and flagships.** Record sources and derivatives in
   `data/media_manifest.json`. Leave `~/Videos/` untouched. Remux H.264
   High MP4s (F1–F3 and U8 v1.0.1) losslessly with `-c copy -movflags +faststart`. From F4 and U5–U7
   High 4:4:4 Predictive MP4s create high-clarity H.264 High derivatives using
   `-profile:v high -pix_fmt yuv420p -movflags +faststart` at `1920x1200@30`
   with `-inf dBFS` silence. Use same-origin `walkthrough-web.mp4` for case
   studies. Complete Tier 1 Flagships 1–4 and provide genuine downloadable
   synthetic sample outputs.
3. **Utilities.** Complete Tier 2 Utilities 5–8. Supply 1000x750 `before.png`
   and `after.png` evidence cards and genuine downloadable synthetic sample
   outputs from locked release commits.
4. **Release candidate.** Verify layout and clearance at 390x844, 1440x900
   and 1920x1200. Test HTTP range requests for `<video>` locally. Write
   `README.md` and `docs/CLAIMS.md` and run the full release-candidate gate.
5. **Authorized release.** Obtain authorization for GitHub creation and Pages
   deployment to https://veyrit.github.io/. Verify coexistence with
   https://veyrit.github.io/ops-pipeline-dashboard/ and perform a clean-room
   check on the physical Lenovo running Debian 13 before Stage 9 closeout.

## Editorial and evidence rules for every slice

Describe only the shipped versions. U6 and U8 are v1.0.1 and the other six are
v1.0.0. Label public data as synthetic. Six packages use only the CPython
3.13 standard library. F1 and F2 each have one pinned direct runtime
dependency. Never extend the site's dependency statement to all repositories.

Every case study follows this order.

1. Problem & Operational Scope
2. Walkthrough
3. Architecture Diagram
4. Verified Benchmarks, Artifacts & Trust Boundaries
5. Clean-Room Reproduction & GitHub Repository

Use “Workflow summary” above the five ordered steps in each walkthrough.
Give the release tag, full 40-character commit and tree SHAs, artifact names,
byte counts and complete SHA-256 digests for the wheel, architecture and release
MP4. Link the exact GitHub Release download. Attribute timings by host, workload,
trial basis and measurement commit where recorded. Retain all historical caveats.
Provide reproduction commands that run outside private `.git/` directories.
Never infer release performance from an earlier benchmark or generalize results
beyond the synthetic fixtures. Keep the automated checks aligned with these rules.
Reject hype, placeholders and misleading metrics, including “zero-defect”,
“bulletproof”, “100% safe”, “enterprise-grade”, “TODO”, “lorem ipsum” and
“coming soon”.

### F1 · reconciliation-engine

Describe in-memory reconciliation of two CSVs in USD integer cents. Use
`openpyxl==3.1.5` for write-only XLSX export. The workbook ceiling is 1,048,575
source rows. The benchmark used 100,000 rows per side. Row and column reordering
preserves matching outcomes. Never promise byte-identical XLSX archives after
reordering.

### F2 · invoice-extraction-pipeline

Limit extraction to the documented USD text format and two single-page text-PDF
layouts. Route scans, encrypted PDFs and unsupported layouts to human review.
The 800 pass / 400 review split describes synthetic fixture composition.
It measures neither OCR nor LLM accuracy. State both `SUBTOTAL_HALF_UP` and
`PER_LINE_HALF_UP` tax rounding, vendored `pypdf==6.21.4`, and timing in one
fresh CLI process with normal OS file caches.

### F3 · ops-pipeline-dashboard

Describe four-feed SQLite reconciliation. Link the “published interactive
snapshot (2026-12-03 data vintage)” at
https://veyrit.github.io/ops-pipeline-dashboard/. Never call it a live
warehouse. Client-side filters narrow evidence rows while headline KPIs and
the chart retain full dataset totals. Attribute Huawei timings to
`43326e7e6484a63c508e399a78b5737198200166` and Lenovo Debian 13 timings to
`b2e6b71fe227804e0c4e4376e19ee87fb8f43993`.

### F4 · zero-trust-mcp

Lead with the two fixed read-only tools `list_orders` and `region_totals`
over a local SQLite rollback-journal snapshot. Exclude arbitrary natural-language
SQL generation. State the per-process 60/10s rate limit. The downstream AI host
owns authorization. Tamper evidence against a rewritten history depends on a
trusted checkpoint kept out of band. For the 1,000-row summary distinguish the Huawei three-trial p50
of 44.237 ms from Lenovo's reported 18.141 ms.

### U5 · data-cleaner-scrambler

Describe policy-scoped pseudonymization. Never promise universal anonymization.
Date intervals stay exact between dates sharing the same derived entity offset.
Cross-entity intervals can shift. Unruled columns pass through. Pseudonyms
remain linkable within a shared domain and namespace. Clean mode quarantines
raw JSON arrays and scramble mode quarantines HMACs only. Separate the
5,000-row stress oracle from the 50,000-row benchmark.

### U6 · webhook-sync-bridge

State prominently that preventing a duplicate target side effect after a
post-POST worker crash requires the target receiver to persist and honor
`Idempotency-Key` atomically. Never say “Deliver once”. Label the 5,000-event
measurements as historical v1.0.0 Step 4 results. Show v1.0.1 at
`4c2f12f1cddc71a768885e87d70615df519d8bad` with 403 tests and 169/169
mutations. The `webhook_bridge/*.py` runtime logic was unchanged. The 1.0.1
package metadata changed the wheel hash.

Qualify cross-feed ordering with a shared configured ordering namespace
and comparable monotonic sequence numbers. Document literal IPv4
`http://127.0.0.1:<port>/<path>` HTTP peers, external retention of both
hash-chain heads to detect privileged SQLite rewrites, separate delivery-policy
retention to check historical lease and retry schedules, and per-entity
blocking behind unfinished or dead-lettered predecessors.

### U7 · executive-reporting-engine

`exec_report` computes in exact integer cents with zero floats. It bounds
values to ±900,719,925,474,099 cents within the 53-bit binary64 integer-cent
domain. Spreadsheet applications store most decimal fractions approximately
in IEEE-754 binary64 and display them rounded to two decimal places. Never
claim “2^53 - 1 significand bits” or exact decimal fraction storage. Non-ASCII PDF text
uses visible `\uXXXX` escapes up to `U+FFFF` and `\UXXXXXXXX` escapes above it. Attribute 182 ms to
historical Step 4 before two-pass verifier hardening, verifying a 4-file report
pack generated from 50,000 ledger rows. Omit pack verification throughput
including “275,267 rows/s” and “275267 rows/s”.

### U8 · data-qa-harness

Use “10 lower order-statistic quantiles” for p10..p90 plus p95, with 0-indexed
`(q * (n - 1)) // 100`. Reject “ten deciles”, “nearest-rank” and obsolete
recording-correction notes throughout the site, including the U8 walkthrough. Report
1,027 ms for verifying the 3-file regression bundle generated from 50,000 input
rows. A `verify-bundle` artifact-integrity pass can return `rc=0` even on a
consistent FAIL bundle. Dataset quality is a separate result. Statistical drift
flags configured baseline differences and cannot prove business harm.

### U7 and U8 · two-pass verification

Describe detection of tested metadata, closed-inventory and byte changes
between passes, including 4 ms coarse-clock simulations, under trusted-parent
and stable-input assumptions. Exclude claims of an atomic multi-file filesystem
snapshot or universal kernel guarantees.
