"""Local preparation only. Run locked source exports in /tmp and retain public evidence."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from registry import load_registry

FIXTURES = Path("tests/fixtures/synthetic")
EVIDENCE = {
    "ops-pipeline-dashboard": (
        ".git/flagship3-step7/43326e7e6484a63c508e399a78b5737198200166/"
        "attempt-m_bopndc/release-candidate", 1000, 750, (72040, 71540)),
    "zero-trust-mcp": (".git/flagship4-step6/outputs/repair-btrfs", 1200, 900, (1081090, 1081090)),
}


def run(cwd, *argv):
    env = dict(os.environ, GIT_PAGER="cat", PIP_NO_INDEX="1", PYTHONDONTWRITEBYTECODE="1",
               TMPDIR=str(cwd), TZ="UTC")
    return subprocess.check_output(argv, cwd=cwd, env=env, timeout=120)


def export(tmp, project):
    src = tmp / project["slug"]
    src.mkdir()
    git = ("git", "--no-optional-locks", "-C", ROOT.parent / src.name)
    commit = project["release_commit"]
    tree = run(tmp, *git, "rev-parse", commit + "^{tree}").decode().strip()
    if tree != project["release_tree"]:
        raise ValueError(f"wrong release tree for {src.name}")
    data = run(tmp, *git, "archive", "--format=tar", commit)
    with tarfile.open(fileobj=BytesIO(data)) as archive:
        archive.extractall(src, filter="data")
    return src


def reconciliation(src, project):
    # The sibling interpreter supplies pinned openpyxl. Import the actual engine
    # from the archive. Use the release commit time for the document properties
    # and ZIP entries before the engine itself hashes the final workbook.
    interpreter = ROOT.parent / src.name / ".venv/bin/python"
    epoch = run(src, "git", "--no-optional-locks", "-C", ROOT.parent / src.name,
                "show", "-s", "--format=%ct", project["release_commit"]).decode().strip()
    run(src, interpreter, "-I", "-B", "-c", """
import datetime, os, sys, time
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
epoch = int(sys.argv[1])
os.umask(0o022)

class ReleaseTime(datetime.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls.fromtimestamp(epoch, tz)

datetime.datetime = ReleaseTime
time.localtime = lambda seconds=None: time.gmtime(epoch)
import openpyxl, reconciliation
from reconciliation.cli import main

if openpyxl.__version__ != "3.1.5" or not Path(reconciliation.__file__).is_relative_to(Path.cwd()):
    raise ValueError("unexpected exporter or engine")
raise SystemExit(main(sys.argv[2:]))
""", epoch, FIXTURES / "example1_left.csv", FIXTURES / "example1_right.csv", "export")
    return {
        "example1-left.csv": (src / FIXTURES / "example1_left.csv").read_bytes(),
        "example1-right.csv": (src / FIXTURES / "example1_right.csv").read_bytes(),
        "reconciliation.xlsx": (src / "export/reconciliation.xlsx").read_bytes(),
        "manifest.json": (src / "export/manifest.json").read_bytes(),
    }


def invoices(src, python, lib):
    wheel = src / "vendor/pypdf-6.21.4-py3-none-any.whl"
    if sha256(wheel.read_bytes()).hexdigest() != "33e4fb41ca352810eb4e9838aa0d82d6888a5f8bf682f43e99cce5faa666255c":
        raise ValueError("vendored wheel differs from requirements.lock")
    with ZipFile(wheel) as archive:
        archive.extractall(lib)
    files = ("invoice_labeled.pdf", "invoice_table.pdf", "tax_subtotal_half_up.txt", "subtotal_mismatch.txt")
    job = {"documents": [{"source_document_id": f"SYN-{i:02d}", "invoice": name}
                         for i, name in enumerate(files, 1)]}
    (src / FIXTURES / "job.json").write_text(json.dumps(job), encoding="utf-8")
    run(src, *python, "-m", "invoice_pipeline", "batch", FIXTURES / "job.json",
        "--manifest", "batch-manifest.json", "--queue", "review.sqlite")
    return {
        "invoice-labeled.pdf": (src / FIXTURES / files[0]).read_bytes(),
        "subtotal-mismatch.txt": (src / FIXTURES / files[-1]).read_bytes(),
        "batch-manifest.json": (src / "batch-manifest.json").read_bytes(),
    }


def operations(src, python):
    def cli(action, *args):
        return run(src, *python, "-m", "ops_pipeline", action, "--db", "warehouse.sqlite", *args)

    cli("run-batch", "--batch-dir", "fixtures")
    receipt = cli("receipt", "--batch-id", "demo-001")
    report = cli("report")
    cli("run-batch", "--batch-dir", "fixtures")
    if cli("receipt", "--batch-id", "demo-001") != receipt or cli("report") != report:
        raise ValueError("identical batch replay changed the fixture results")
    return {"batch-receipt.json": receipt, "reconciliation-report.json": report}


def connector(src, python):
    run(src, *python, "-c", """
import json
from pathlib import Path
from scripts.case_evidence import study

root = Path.cwd() / "session"
root.mkdir(mode=0o700)
before, after = study(root)
before["events"] = [json.loads(line) for line in (root / "denial/events.jsonl").read_bytes().splitlines()]
after["export"] = json.loads((root / "retained/export.json").read_bytes())
for filename, record in (("denied-drift-audit.json", before), ("admitted-session-audit.json", after)):
    Path(filename).write_text(json.dumps(record, indent=2, sort_keys=True, allow_nan=False) + "\\n",
                              encoding="utf-8")
""")
    return {name: (src / name).read_bytes() for name in ("denied-drift-audit.json", "admitted-session-audit.json")}


def evidence(project):
    slug = project["slug"]
    parent, width, height, sizes = EVIDENCE[slug]
    for name, size in zip(("before", "after"), sizes, strict=True):
        source = ROOT.parent / slug / parent / (name + ".png")
        raw = source.read_bytes()
        if (len(raw) != size or raw[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
                or struct.unpack_from(">II", raw, 16) != (width, height)
                or sha256(raw).hexdigest() != project[name + "_png_sha256"]):
            raise ValueError(f"unexpected evidence for {slug}/{name}")
        yield f"site/assets/evidence/{slug}/{name}.png", raw


def generate(tmp, project):
    src = export(tmp, project)
    if project["order"] == 1:
        return reconciliation(src, project)

    # An ephemeral venv makes -I -B -m work without PYTHONPATH, pip or a global install.
    run(src, sys.executable, "-I", "-B", "-m", "venv", "--without-pip", ".venv")
    python = (src / ".venv/bin/python3.13", "-I", "-B")
    lib = Path(run(src, *python, "-c", "import sysconfig; print(sysconfig.get_path('purelib'))").decode().strip())
    if not lib.is_relative_to(src):
        raise ValueError("interpreter escaped the temporary export")
    (lib / "release.pth").write_text(str(src) + "\n", encoding="utf-8")
    if project["order"] == 2:
        return invoices(src, python, lib)
    if project["order"] == 3:
        return operations(src, python)
    return connector(src, python)


def publish(relative, data):
    target = ROOT / relative
    for parent in reversed(target.relative_to(ROOT).parents):
        if (ROOT / parent).is_symlink():
            raise ValueError(f"unexpected symlink in {relative}")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.is_symlink() or (target.exists() and (not target.is_file() or target.stat().st_nlink != 1)):
        raise ValueError(f"unsafe output at {relative}")
    if not target.exists() or target.read_bytes() != data:
        target.write_bytes(data)
    if target.read_bytes() != data:
        raise ValueError(f"publication mismatch at {relative}")


def main():
    from samples_gate import parse_json
    # Refresh only the flagship prefix of the shared manifest.
    path = ROOT / "data/samples_manifest.json"
    if path.is_symlink() or path.parent.is_symlink():
        raise ValueError("unsafe sample manifest")
    existing = parse_json(path.read_bytes())["samples"] if path.exists() else []
    if len(existing) not in (0, 11, 26):
        raise ValueError("unexpected existing sample count")
    utilities = existing[11:]
    outputs, samples = {}, []
    with TemporaryDirectory(dir="/tmp", prefix="veyrit-samples-") as tmp:
        for project in load_registry(ROOT)[:4]:
            slug = project["slug"]
            for name, content in generate(Path(tmp), project).items():
                outputs[f"site/assets/samples/{slug}/{name}"] = content
                samples.append(dict(slug=slug, release_commit=project["release_commit"], filename=name,
                                    bytes=len(content), sha256=sha256(content).hexdigest()))
            if slug in EVIDENCE:
                outputs.update(evidence(project))
    for relative, data in outputs.items():
        publish(relative, data)
    encoded = json.dumps({"samples": samples + utilities}, indent=2, allow_nan=False) + "\n"
    publish("data/samples_manifest.json", encoded.encode("utf-8"))
    print(f"Verified {len(samples)} samples and {len(outputs) - len(samples)} evidence images")


if __name__ == "__main__":
    main()
