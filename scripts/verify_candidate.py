"""Run the release checks in order and print only reproducible results on success."""
from fractions import Fraction
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from samples_gate import parse_json
from verify_mutations import MUTATIONS


def discover():
    suite = unittest.TestLoader().discover(str(ROOT / "tests"))
    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log).run(suite)
    if (not result.wasSuccessful() or result.skipped or result.expectedFailures
            or result.testsRun < 148):
        raise ValueError("incomplete or unsuccessful test suite\n" + log.getvalue())
    return result.testsRun


def run(script):
    proc = subprocess.run([sys.executable, "-I", "-B", "scripts/" + script], cwd=ROOT,
                          capture_output=True, timeout=360)
    if proc.returncode:
        raise ValueError(f"{script} failed\n" + (proc.stdout + proc.stderr).decode(errors="replace"))
    return proc.stdout.decode("utf-8").splitlines()


def check_mutations(lines, tests):
    total = len(MUTATIONS)
    if (total < 54 or len(lines) != total + 2 or lines[0] != f"Clean control passed with {tests} tests"
            or lines[-1] != f"MUTATIONS PASS {total}/{total}; clean controls passed before and after"):
        raise ValueError("mutation suite or controls incomplete")
    for line, (module, _, _, test) in zip(lines[1:-1], MUTATIONS, strict=True):
        prefix = f"KILLED {module} {test} "
        if not re.fullmatch(re.escape(prefix) + r"ran=[1-9][0-9]* failures=[1-9][0-9]* errors=0", line):
            raise ValueError(f"unconfirmed mutant for {module} in {test}")
    return total


def report(script, marker):
    lines = run(script)
    if len(lines) != 2 or lines[-1] != marker:
        raise ValueError(f"missing verification report from {script}")
    return parse_json(lines[0].encode("utf-8"))


def verify():
    if sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 13):
        raise ValueError("CPython 3.13 required")
    tests = discover()
    killed = check_mutations(run("verify_mutations.py"), tests)
    site = report("verify_site.py", "SITE GATES PASS")
    http = report("http_range_gate.py", "HTTP RANGE GATES PASS")
    if (site["files"] != 75 or http["http_routes_verified"] != site["files"] - 1
            or http["range_videos_verified"] != site["web_mp4"] or site["web_mp4"] != 8):
        raise ValueError("site and HTTP inventories disagree")
    minimum = min(map(Fraction, site["min_px"].values()))
    return dict(tests_passed=tests, mutations_killed=killed, site_sha256=site["site_sha256"],
                http_routes_verified=http["http_routes_verified"],
                range_videos_verified=http["range_videos_verified"],
                min_contrast_ratio=site["min_contrast_ratio"], min_focus_ratio=site["min_focus_ratio"],
                viewports_verified=site["viewports_verified"], min_svg_px=str(minimum))


if __name__ == "__main__":
    try:
        print(json.dumps(verify(), sort_keys=True, allow_nan=False))
    except (KeyError, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"Candidate verification failed — {exc}")
    print("CANDIDATE GATES PASS")
