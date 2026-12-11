# Stage 9 status

Slice 3 is the local candidate on `main`, based on
`25e046f261e109266ae170b3f38ed099dae57ccc`. Leave it staged for independent
read-only `agy` Auditor review. No commit, tag, push or deployment is authorized.

All eight case studies now include verified tables, downloads and walkthroughs.
The 75-file site contains 26 synthetic samples, 12 released evidence cards and
eight web MP4s. The board pack has four files. Its page 1 PNG is a separate
sample. The QA bundle passes integrity checks while its dataset verdict is FAIL.
The static homepage and separate dashboard snapshot route are unchanged.

Run the three offline gates in `AGENTS.md` with CPython 3.13. They need only
the checked-in files. The suite has 148 tests and 54 mutations, retaining all
102 previous tests and the original 33 mutations in order.

For a local utility refresh, run `python3.13 -I -B scripts/build_utility_samples.py`
on Huawei. It uses temporary release archives, a disposable synthetic scramble
key, repeatable demo lease nonces and `pdftoppm` at 150 dpi. Only the demo
overrides lease randomness. The released bridge uses fresh random tokens.
Check regenerated manifests against the pins in `scripts/verify_site.py`.
Gitleaks retains its defaults with one exception for the exact public HMAC
fingerprint line in the synthetic scramble receipt at its published path.

Viewport and HTTP range checks, release documentation, authorized deployment
and physical Lenovo verification remain in Slices 4 and 5.
