# Stage 9 status

The v1.0.1 forward patch is staged on `main` for independent read-only
Auditor review. Its parent is `0fbb15e0d17f1b785fa13850dc3ef5da991b6320`.
The v1.0.0 tag, closeout branch, manifests and release assets are unchanged.
No commit, tag or push is authorized.

The patch qualifies U6 ordering and delivery limits, corrects the U8 recording
beside the player, and updates all eight walkthrough headings. The rebuild
test starts from frozen inputs under each umask.

Run `python3.13 -I -B scripts/verify_candidate.py` with the environment in
`README.md`. The gate covers 210 tests, 75 mutations, 74 routes and eight
video range checks. The separate Firefox check covered the full U6 and U8
pages at 390 px wide with no horizontal document overflow.

| Input | SHA-256 |
| --- | --- |
| `data/portfolio_registry.json` | `d2af39dc7f53dba7f1f7010521d783377bc4e5226d73f0460e981b67d6f131b9` |
| `data/media_manifest.json` | `795a0dd6752ada334ce728648782e5ec29e8b1fe3a823992c6b88ef03a508b80` |
| `data/samples_manifest.json` | `9030ec14917f0511cadc57d30a906fd1b193997d17a7ef4430ee78a5ebb132a2` |
| `site_sha256` | `ba54e7cf0e0d3547573c12aa693b97cfc2fc34be3b960be55e54bf14b5743ff5` |
