"""Local preparation only. Run each released utility in a disposable private export."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_flagship_samples import export, publish, run
from registry import load_registry
from samples_gate import EVIDENCE, SAMPLES, parse_json, preview, verify_png

CANDIDATES = {
    "data-cleaner-scrambler": "utility5-step4",
    "webhook-sync-bridge": "utility6-v1.0.1",
    "executive-reporting-engine": "utility7-step4",
    "data-qa-harness": "utility8-step4",
}
FLAGSHIP_MANIFEST_SHA = "727ef3de37da0ed57f04fcfd74a836f1c0aa05dd2a9ef2012027eca2ac88e438"


def prepare_cleaner(src):
    if not src.resolve().is_relative_to("/tmp"):
        raise ValueError("scramble requires a temporary export")
    # Keep the synthetic key entirely inside the temporary child's working directory.
    run(src, sys.executable, "-I", "-B", "-c", """
from hashlib import sha256
import json, os, sys
from pathlib import Path
from zipfile import ZIP_STORED
sys.path.insert(0, str(Path.cwd()))
from scripts.demo import invoke
from scripts.stress_data import generate_demo, write_xlsx

_, orders, oracle = generate_demo()
write_xlsx(orders, Path("orders.xlsx"), compression=ZIP_STORED)
policy = "examples/orders.policy.json"
key = Path("private.json")
with os.fdopen(os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as file:
    json.dump(dict(format_version=1, key_id="synthetic-demo",
                   secret_hex=sha256(b"veyrit-stage9-u5-synthetic-demo").hexdigest()), file)
try:
    result = invoke("scramble", "--policy", policy, "--input", "orders.xlsx",
                    "--out-dir", "bundle", "--key-file", key, "--write-xlsx")
    proof = invoke("verify-receipt", "--policy", policy, "--receipt", "bundle/receipt.json",
                   "--key-file", key)
finally:
    key.unlink()
if (not proof["hmac_verified"] or proof["artifacts_verified"] != 3
        or any(n != oracle["orders"][k] for k, n in result["counts"].items())):
    raise ValueError("scrambler output failed release checks")
""")
    return {name: (src / "bundle" / name).read_bytes()
            for name in ("scrambled.csv", "workbook.xlsx", "quarantine.csv", "receipt.json")}


def evidence(p):
    slug = p["slug"]
    parent = ROOT.parent / slug / ".git" / CANDIDATES[slug] / "release-candidate"
    width, height, sizes = EVIDENCE[slug]
    for phase, size in zip(("before", "after"), sizes, strict=True):
        path = parent / phase / f"{phase}.png"
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW), "rb") as file:
            data = file.read(size + 1)
        if len(data) != size:
            raise ValueError(f"wrong evidence size at {path}")
        verify_png(data, width, height, p[f"{phase}_png_sha256"])
        yield f"site/assets/evidence/{slug}/{phase}.png", data


def encode(records):
    return (json.dumps({"samples": records}, indent=2, allow_nan=False) + "\n").encode()


def flagship_records():
    path = ROOT / "data/samples_manifest.json"
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError("unsafe sample manifest")
    original = path.read_bytes()
    records = parse_json(original)["samples"][:11]
    first = encode(records)
    if sha256(first).hexdigest() != FLAGSHIP_MANIFEST_SHA or not original.startswith(first.removesuffix(b"\n  ]\n}\n")):
        raise ValueError("frozen flagship records changed")
    for record in records:
        item = ROOT / "site/assets/samples" / record["slug"] / record["filename"]
        if item.resolve() != item or sha256(item.read_bytes()).hexdigest() != record["sha256"]:
            raise ValueError("frozen flagship sample changed")
    return records


def main():
    from bridge_sample import prepare_bridge
    from report_sample import prepare_report
    from qa_sample import prepare_qa

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slug", help="reproduce only one utility while verifying and preserving the other 22 sample records")
    selected = parser.parse_args().slug

    projects = load_registry(ROOT)
    utility_slugs = {p["slug"] for p in projects[4:]}
    if selected is not None and selected not in utility_slugs:
        raise ValueError(f"unknown utility slug {selected!r}")

    existing_by_slug = {}
    if selected is not None:
        existing_all = parse_json((ROOT / "data/samples_manifest.json").read_bytes())["samples"]
        for item in existing_all[11:]:
            existing_by_slug.setdefault(item["slug"], []).append(item)

    records, outputs = flagship_records(), {}
    prepare = (prepare_cleaner, prepare_bridge, prepare_report, prepare_qa)
    for p, generate in zip(projects[4:], prepare, strict=True):
        slug = p["slug"]
        if selected is not None and slug != selected:
            kept = existing_by_slug[slug]
            if [r["filename"] for r in kept] != list(SAMPLES[slug]):
                raise ValueError(f"existing sample order mismatch for {slug}")
            blobs = {}
            for item in kept:
                fp = ROOT / "site/assets/samples" / slug / item["filename"]
                raw = fp.read_bytes()
                if (item["release_commit"] != p["release_commit"] or len(raw) != item["bytes"]
                        or sha256(raw).hexdigest() != item["sha256"]):
                    raise ValueError(f"frozen utility sample changed for {slug}/{item['filename']}")
                blobs[item["filename"]] = raw
                records.append(item)
            preview(slug, blobs)
            for phase, data in evidence(p):
                if (ROOT / phase).read_bytes() != data:
                    raise ValueError(f"frozen utility evidence changed at {phase}")
            continue
        with TemporaryDirectory(dir="/tmp", prefix="veyrit-utility-") as tmp:
            samples = generate(export(Path(tmp), p))
        if set(samples) != set(SAMPLES[slug]):
            raise ValueError(f"unexpected sample inventory for {slug}")
        preview(slug, samples)
        for name in SAMPLES[slug]:
            content = samples[name]
            outputs[f"site/assets/samples/{slug}/{name}"] = content
            records.append(dict(slug=slug, release_commit=p["release_commit"], filename=name,
                                bytes=len(content), sha256=sha256(content).hexdigest()))
        outputs.update(evidence(p))
    for path, data in outputs.items():
        publish(path, data)
    publish("data/samples_manifest.json", encode(records))
    print("Verified 15 utility samples and 8 evidence images. Preserved 11 flagship samples.")


if __name__ == "__main__":
    main()
