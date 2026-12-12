# veyrit.github.io

[veyrit.github.io](https://veyrit.github.io/) collects engineering case studies
for eight released CPython 3.13 systems for business operations and AI
infrastructure. The public datasets are 100% synthetic. Each study pairs a
walkthrough with a diagram, downloadable outputs and instructions to reproduce
the release checks.

The static site uses no JavaScript, trackers or external assets. The homepage
loads eight posters. Video players live on the case-study pages and use
`preload="none"`.

## Released systems

Six packages use only the standard library. Two packages each pin one direct
runtime dependency. The reconciliation engine uses `openpyxl==3.1.5` for XLSX
export. The invoice pipeline vendors `pypdf==6.21.4` for offline use.

| Order | Tier | System & case-study route | Version | 40-character release commit | Runtime dependencies | Verified tests / mutations |
| ---: | ---: | --- | --- | --- | --- | ---: |
| 1 | 1 | [reconciliation-engine](https://veyrit.github.io/case-studies/reconciliation-engine/) | `v1.0.0` | `bfc701ef08d025b62b3740d7251ba56211e2a1b9` | `openpyxl==3.1.5` | 163 / 4 |
| 2 | 1 | [invoice-extraction-pipeline](https://veyrit.github.io/case-studies/invoice-extraction-pipeline/) | `v1.0.0` | `7f85fc23d11805d3d9b0da12846c8b7d0960fb78` | `pypdf==6.21.4` | 78 / 86 |
| 3 | 1 | [ops-pipeline-dashboard](https://veyrit.github.io/case-studies/ops-pipeline-dashboard/) | `v1.0.0` | `b2e6b71fe227804e0c4e4376e19ee87fb8f43993` | Stdlib only | 117 / 75 |
| 4 | 1 | [zero-trust-mcp](https://veyrit.github.io/case-studies/zero-trust-mcp/) | `v1.0.0` | `b665e66a6ab45865fe00ea2b65d6536d759bdb3b` | Stdlib only | 306 / 226 |
| 5 | 2 | [data-cleaner-scrambler](https://veyrit.github.io/case-studies/data-cleaner-scrambler/) | `v1.0.0` | `411509dac91550d10a2846fe5b1f6d7b47888428` | Stdlib only | 399 / 135 |
| 6 | 2 | [webhook-sync-bridge](https://veyrit.github.io/case-studies/webhook-sync-bridge/) | `v1.0.1` | `4c2f12f1cddc71a768885e87d70615df519d8bad` | Stdlib only | 403 / 169 |
| 7 | 2 | [executive-reporting-engine](https://veyrit.github.io/case-studies/executive-reporting-engine/) | `v1.0.0` | `a2952d0c2e8059f5c3622276bb4b1660064e5ae0` | Stdlib only | 446 / 213 |
| 8 | 2 | [data-qa-harness](https://veyrit.github.io/case-studies/data-qa-harness/) | `v1.0.0` | `409eecf0a6030910da85d9a31f38f3318fa46bbc` | Stdlib only | 922 / 298 |

The counts are tests passed and mutations killed at the listed releases.
See [the claims register](docs/CLAIMS.md) for measurement conditions and
operational limits.

`/case-studies/ops-pipeline-dashboard/` serves the static engineering study.
The project’s separate [published interactive snapshot (2026-12-03 data vintage)](https://veyrit.github.io/ops-pipeline-dashboard/)
keeps its own Pages route.

## What the checks cover

The site includes 26 synthetic sample artifacts (including the 8-page PDF page-1 preview) and 12 evidence cards.

`scripts/svg_gate.py` uses `Fraction` bounding boxes to check `>= 8 px` clearance
from strokes and edges on the generated poster SVGs and `site/assets/mark.svg`.
The eight imported architecture.svg diagrams undergo separate checks for XML
safety and exact byte/SHA-256 identity against their locked upstream releases.

`+faststart` places `moov` before `mdat`. Each web video carries its complete
`moov` atom in the first 64 KiB. This keeps a late `moov` atom from
delaying playback startup or requiring extra tail range seeks before metadata parses.

## Verify an offline copy

From a clean checkout or export, use CPython 3.13 with a writable temporary
directory and permission to bind the loopback interface. The verifier uses
only the standard library and checked-in files. No installation, browser,
credentials, sibling repositories or original recordings are required.

```sh
export GIT_PAGER=cat PIP_NO_INDEX=1 PYTHONDONTWRITEBYTECODE=1
python3.13 -I -B scripts/verify_candidate.py
```

The command runs the full test suite, mutation tests, site and documentation
checks, then HTTP range probes. A successful run prints a JSON summary followed
by `CANDIDATE GATES PASS`. To preview the same files locally, run the command
below and open [the loopback root](http://127.0.0.1:8000/). Stop with Ctrl+C.

```sh
python3.13 -I -B scripts/http_range_gate.py --serve --port 8000
```

## Repository map

| Directory | Contents |
| --- | --- |
| `data/` | Release registry and frozen media and sample manifests |
| `scripts/` | Deterministic generator, local preparation helpers and offline gates |
| `site/` | Complete public payload, including HTML, CSS and downloadable assets |
| `docs/` | Claim boundaries and supporting checks |
| `tests/` | Positive controls and tamper cases |

Edit the sources under `scripts/` and regenerate with
`python3.13 -I -B scripts/build_site.py`. Review any changed evidence before
updating the digests in both documents.

## Candidate digests

| Input | SHA-256 |
| --- | --- |
| `data/portfolio_registry.json` | `d2af39dc7f53dba7f1f7010521d783377bc4e5226d73f0460e981b67d6f131b9` |
| `data/media_manifest.json` | `795a0dd6752ada334ce728648782e5ec29e8b1fe3a823992c6b88ef03a508b80` |
| `data/samples_manifest.json` | `9030ec14917f0511cadc57d30a906fd1b193997d17a7ef4430ee78a5ebb132a2` |
| `site_sha256` | `ba54e7cf0e0d3547573c12aa693b97cfc2fc34be3b960be55e54bf14b5743ff5` |

## Publication

`.github/workflows/tests.yml` runs the candidate gate on pushes, pull requests
and manual runs. `.github/workflows/pages.yml` runs on pushes to `main` or
manual dispatch. It requires `.github/workflows/secret-scan.yml` and a passing
`scripts/verify_candidate.py` before uploading only `site/`. The separate
deployment job holds the Pages write and identity-token permissions.

[MIT License](LICENSE) · Copyright (c) 2026 veyrit
