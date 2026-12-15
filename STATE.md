# Stage 9 status

The v1.0.2 forward candidate is staged on `main` for independent read-only
Auditor review. Its parent is `3dc3229fa33181958bb4be6e1bb5d57fd666d1da`
(`v1.0.1`, GitHub Release `479520492`). Historical `v1.0.0`
(`0fbb15e0d17f1b785fa13850dc3ef5da991b6320`, GitHub Release `479189679`),
`v1.0.1`, both closeout branches and private release receipts remain
untouched. No commit, tag or push is authorized.

The candidate imports `data-qa-harness` `v1.0.1`
(`4a26ec50b72dacf31a799c2ee529694751ac28e0`), replaces only the U8 web video
via a lossless `+faststart` remux of the H.264 High source recording,
reproduces the four U8 sample artifacts with unchanged bytes, keeps the
50,000-row U8 benchmark tied to `409eecf0a6030910da85d9a31f38f3318fa46bbc`,
removes the obsolete U8 player note, and tightens U6 literal `127.0.0.1`
loopback and retained-evidence claims, U7 `\uXXXX`/`\UXXXXXXXX` PDF escape
wording, and F1/F4 host-revision benchmark attributions.

Run `python3.13 -I -B scripts/verify_candidate.py` with the environment in
`README.md`. The gate covers 213 tests, 78 mutations, 74 routes and eight
video range checks. The separate isolated-profile Firefox check verified the
six changed pages and U8 video player across 390x844, 1440x900 and 1920x1200
with zero horizontal document overflow.

| Input | SHA-256 |
| --- | --- |
| `data/portfolio_registry.json` | `55c066ad8756ca50e7d8a1de9ed227d9c7a7cb9eab4d740b99169c5d56ba7156` |
| `data/media_manifest.json` | `f04344738e64d88843b4fc0dcefed764cd222631f6d1fbe5ab3474bb963090d6` |
| `data/samples_manifest.json` | `d28b980ad42492a70cd4ed1cc282d2c035a85dde7f62f06646947d9291b1c008` |
| `site_sha256` | `7865a1b68d046704e35d8a95938c497d6b22cd58ba60a0d42cc3081ac9130520` |
