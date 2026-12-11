# Stage 9 status

Slice 2 is the local candidate on `main`, based on
`cf8481f8af14bff72953a4abfbb21a68bf0411db`. Leave it staged for independent
read-only `agy` Auditor review. No commit, tag, push or deployment is authorized.

The static homepage retains eight poster cards. Each case study has a same-origin
walkthrough. The four flagship studies include tables derived from 11 synthetic
sample files. The dashboard and MCP studies also show four released PNGs.
The separate dashboard snapshot at `/ops-pipeline-dashboard/` uses 2026-12-03 data.

Run the three offline gates in `AGENTS.md` with CPython 3.13. They use the
checked-in assets and manifests. The closed site inventory contains 52 files.
The 62 original tests remain, with inventory counts and rebuild inputs updated
for Slice 2. The first 20 mutations remain in their original order.

Only a local refresh on Huawei needs the source repositories or recordings.
`scripts/build_media.py` checks the originals and prepares derivatives in
`/tmp` with FFmpeg and FFprobe. `scripts/build_flagship_samples.py` runs
temporary exports of the four release commits. The XLSX writer uses the release
commit clock for reproducible timestamps. Compare any regenerated manifests
with the reviewed hashes in `scripts/verify_site.py` before accepting changes.

Slice 3 covers the four specialist utilities. Viewport and HTTP range tests,
release documentation, authorized deployment and physical Lenovo verification
remain in Slices 4 and 5.
