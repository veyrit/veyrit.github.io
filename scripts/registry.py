"""Frozen release evidence. The pins cover every field, including historical qualifiers."""
from hashlib import sha256
import json
from pathlib import Path
import re

PINS = {
    "reconciliation-engine": "deaf4eeba1f4ed852e415aa0d7fde12654212116c687b87dc58120a9235192cf",
    "invoice-extraction-pipeline": "0c3dbad99f61102976c43f5272971b0d9e1e49b963446d27a947a62bc003a43b",
    "ops-pipeline-dashboard": "f067ae9b1e8babcdb2df3a24fec8cc5193137610f264845cbb28065a496034a9",
    "zero-trust-mcp": "d3448b469ebe8349216dc7124f56f9c87990ad5080b193ef39323f5d7ecbf798",
    "data-cleaner-scrambler": "f1b2a9b0a098bc6c6ec3500d5546d3584c142833a9b7a50f79b09be3f7467170",
    "webhook-sync-bridge": "24fcf5effd048ea316788ff4327fb547d801712540a2ff8985ac32a77b5d06e2",
    "executive-reporting-engine": "e194d7ca1cf5ab3f12dc5acd7680983c88862e59936a4b5b5275571c6c83cb8f",
    "data-qa-harness": "6471f903c388697d2e6bbe8c9df8d4643ac1cad0ac8940a63a22897251937c40",
}


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def load_registry(root: Path):
    path = root / "data/portfolio_registry.json"
    if path.parent.is_symlink() or path.is_symlink() or not path.is_file():
        raise ValueError("missing or unsafe registry")
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    if not isinstance(data, dict) or set(data) != {"projects"}:
        raise ValueError("expected a single projects array")
    items = data["projects"]
    if not isinstance(items, list) or len(items) != 8:
        raise ValueError("expected eight releases")
    for n, (slug, p) in enumerate(zip(PINS, items, strict=True), 1):
        if not isinstance(p, dict) or p.get("slug") != slug or p.get("order") != n:
            raise ValueError(f"wrong release at position {n}")
        if p.get("tier") != (1 if n <= 4 else 2) or p.get("version") != ("v1.0.1" if n in (6, 8) else "v1.0.0"):
            raise ValueError(f"{slug} tier/version mismatch")
        for name in ("tests_passed", "mutations_killed", "architecture_svg_bytes",
                     "release_mp4_bytes", "wheel_bytes", "release_mp4_frames"):
            if type(p.get(name)) is not int or p[name] < 1:
                raise ValueError(f"{slug} invalid {name}")
        for name in ("release_commit", "release_tree", "architecture_svg_sha256",
                     "release_mp4_sha256", "wheel_sha256"):
            size = 64 if name.endswith("_sha256") else 40
            if not isinstance(p.get(name), str) or not re.fullmatch(rf"[0-9a-f]{{{size}}}", p[name]):
                raise ValueError(f"{slug} invalid {name}")
        canonical = json.dumps(p, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        if sha256(canonical).hexdigest() != PINS[slug]:
            raise ValueError(f"{slug} does not match the frozen release record")
    return items
