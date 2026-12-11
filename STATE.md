# Stage 9 status

Slice 4 is the release candidate staged on `main` for independent read-only
`agy` Auditor review. Its parent is `311aab77e3db9c5662ab3f2e8ef206d18fb203c2`.
Slice 5 requires explicit `publish` authorization before GitHub creation or
deployment. No commit, tag, remote creation or push is authorized here.

Run `python3.13 -I -B scripts/verify_candidate.py` with the environment
in `README.md`. It runs 199 tests, 69 mutations, site and documentation
checks, then 74 public routes and eight video range checks over loopback.
The gate needs no browser, sibling repositories or original recordings.
The first 148 tests and 54 mutations remain covered.

The separate Huawei Firefox smoke check covered all ten pages at 390x844,
1440x900 and 1920x1200. See `docs/CLAIMS.md` for the evidence boundaries.
Live Pages headers, coexistence with the dashboard snapshot and physical
Lenovo Debian 13 verification remain for Slice 5.
