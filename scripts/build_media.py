"""Local Huawei preparation only. The build and offline gates never read these sources."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from media_gate import boxes, verify_record
from registry import load_registry

VIDEOS = Path("/home/operator/Videos")
TAKES = {
    "reconciliation-engine": "veyrit-step73/take-uwsnag4n",
    "invoice-extraction-pipeline": "veyrit-flagship2-step10/take-d7cbf475",
    "ops-pipeline-dashboard": "veyrit-flagship3-step10/take-03b3aec78d70ad4999210ba3fa888014",
    "zero-trust-mcp": "veyrit-flagship4-step9/take-2391e7333c1545d593491e9e4563787a",
    "data-cleaner-scrambler": "veyrit-utility5-step6/take-fc6267ae2988418395f8c801f38d0e49",
    "webhook-sync-bridge": "veyrit-utility6-v1.0.1/take-abd0344ca3d246218a988e1fd042eed6",
    "executive-reporting-engine": "veyrit-utility7-step6/take-9ac86cfc51f24630a4a3f403a6c6d573",
}
PRIVATE_TAKES = {
    "data-qa-harness": (
        ROOT.parent
        / "data-qa-harness/.git/utility8-v1.0.1-recording/takes/f7288def9c3e40948eb54a4ff1eeb193"
        / "clips/c19f2ebaf47e785e3c3d25868122dddf3a10522b953e6c10bdb0278be2c58e92"
    ),
}


def source_copy(project, work):
    slug = project["slug"]
    # F3's published filename differs from the local take. The bytes are identical.
    name = ("ops-dashboard-walkthrough.mp4" if slug == "ops-pipeline-dashboard"
            else project["release_mp4_filename"])
    source = (PRIVATE_TAKES[slug] / name if slug in PRIVATE_TAKES
              else VIDEOS / TAKES[slug] / name)
    with os.fdopen(os.open(source, os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME), "rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size != project["release_mp4_bytes"]:
            raise ValueError(f"{slug} unexpected source type or size")
        data = handle.read(info.st_size + 1)
    if len(data) != info.st_size or sha256(data).hexdigest() != project["release_mp4_sha256"]:
        raise ValueError(f"{slug} unexpected source digest")
    target = work / name
    target.write_bytes(data)
    return target


def stream_hashes(path):
    """Hash the encoded streams independently of the surrounding container."""
    result = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", path, "-map", "0:v:0",
         "-map", "0:a:0", "-c", "copy", "-f", "streamhash", "-hash", "sha256", "-"],
        cwd=path.parent, check=True, capture_output=True,
    )
    video, audio = (line for line in result.stdout.splitlines() if not line.startswith(b"#"))
    return video, audio


def probe(path, project, profile):
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", path],
                           cwd=path.parent, check=True, capture_output=True)
    video, audio = json.loads(probe.stdout)["streams"]
    expected = {
        "codec_name": "h264", "codec_type": "video", "profile": profile,
        "codec_tag_string": "avc1", "width": 1920, "height": 1200, "r_frame_rate": "30/1",
        "nb_frames": str(project["release_mp4_frames"]), "duration": project["release_mp4_duration_s"],
    }
    if profile == "High":
        expected["pix_fmt"] = "yuv420p"
    for field, value in expected.items():
        if video.get(field) != value:
            raise ValueError(f"{path.name} unexpected {field} {video.get(field)!r}")
    if audio["codec_type"] != "audio" or audio["codec_name"] != "aac":
        raise ValueError(f"{path.name} expected AAC audio")
    return video


def check_silence(path):
    audio = subprocess.run(
        ["ffmpeg", "-nostdin", "-hide_banner", "-xerror", "-i", path, "-map", "0:a:0",
         "-af", "astats", "-f", "f32le", "-"],
        cwd=path.parent, check=True, capture_output=True,
    )
    report = audio.stderr.decode().split("] Overall\n")[-1]
    if ("Peak level dB: -inf\n" not in report or "RMS level dB: -inf\n" not in report
            or not re.search(r"Number of samples: [1-9]\d*", report)):
        raise ValueError(f"{path.name} expected digital silence")
    # Check each little-endian float, including both representations of zero.
    pcm = audio.stdout
    if (not pcm or len(pcm) % 4 or any(pcm[i::4].strip(b"\0") for i in range(3))
            or pcm[3::4].strip(b"\0\x80")):
        raise ValueError(f"{path.name} non-silent samples")


def prepare(project, source):
    slug = project["slug"]
    print(f"Preparing {slug}", flush=True)
    profile = project["release_mp4_profile"]
    probe(source, project, profile)
    kinds = [kind for kind, _ in boxes(source.read_bytes())]
    if (kinds.index(b"moov") < kinds.index(b"mdat")) != project["release_mp4_faststart"]:
        raise ValueError(f"{slug} unexpected source box order")
    if profile == "High":
        codec = ["-c", "copy"]
        transform = "lossless_faststart_remux"
    elif profile == "High 4:4:4 Predictive":
        codec = ["-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p",
                 "-crf", "18", "-preset", "slow", "-r", "30", "-c:a", "copy"]
        transform = "h264_high_yuv420p_faststart_transcode"
    else:
        raise ValueError(f"{slug} unsupported source profile")
    output = source.parent / "walkthrough-web.mp4"
    subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", source, "-map", "0:v:0",
         "-map", "0:a:0", *codec, "-movflags", "+faststart", "-map_metadata", "-1", output],
        cwd=source.parent, check=True,
    )
    video = probe(output, project, "High")
    check_silence(output)
    data = output.read_bytes()
    old_video, old_audio = stream_hashes(source)
    new_video, new_audio = stream_hashes(output)
    if old_audio != new_audio or (profile == "High" and old_video != new_video):
        raise ValueError(f"{slug} stream copy changed packet data")
    record = {
        "slug": slug,
        "source_filename": source.name,
        "release_filename": project["release_mp4_filename"],
        "source_bytes": project["release_mp4_bytes"],
        "source_sha256": project["release_mp4_sha256"],
        "source_profile": profile,
        "source_faststart": project["release_mp4_faststart"],
        "web_path": f"assets/media/{slug}/walkthrough-web.mp4",
        "web_bytes": len(data),
        "web_sha256": sha256(data).hexdigest(),
        "web_profile": video["profile"],
        "web_avc_profile_idc": 100,
        "web_pix_fmt": video["pix_fmt"],
        "web_width": video["width"],
        "web_height": video["height"],
        "web_frames": int(video["nb_frames"]),
        "web_duration_s": video["duration"],
        "web_faststart": True,
        "transform": transform,
    }
    verify_record(record, project, data)
    return record, data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--slug", help="prepare only one project while verifying and preserving the other seven")
    selected = parser.parse_args().slug
    projects = load_registry(ROOT)
    if selected is not None and selected not in {p["slug"] for p in projects}:
        raise ValueError(f"unknown project slug {selected!r}")
    manifest_path = ROOT / "data/media_manifest.json"
    existing_by_slug = {}
    if selected is not None:
        existing_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        existing_by_slug = {r["slug"]: r for r in existing_manifest["media"]}

    with tempfile.TemporaryDirectory(dir="/tmp", prefix="veyrit-media-") as directory:
        results = []
        for project in projects:
            slug = project["slug"]
            if selected is not None and slug != selected:
                record = existing_by_slug[slug]
                data = (ROOT / "site" / record["web_path"]).read_bytes()
                verify_record(record, project, data)
                results.append((record, data))
                continue
            work = Path(directory) / slug
            work.mkdir()
            source = source_copy(project, work)
            results.append(prepare(project, source))

    # Keep the published tree untouched until every take passes verification.
    manifest = {"media": [record for record, _ in results]}
    files = {ROOT / "site" / record["web_path"]: data for record, data in results
             if selected is None or record["slug"] == selected}
    files[manifest_path] = (json.dumps(manifest, indent=2) + "\n").encode()
    for path in files:
        if path.resolve() != path or (path.exists() and (not path.is_file() or path.stat().st_nlink != 1)):
            raise ValueError(f"unsafe destination {path}")
    for path, data in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists() or path.read_bytes() != data:
            path.write_bytes(data)
        if path.read_bytes() != data:
            raise ValueError(f"failed to publish {path}")
    print(f"{1 if selected else len(results)} walkthrough(s) prepared; all {len(results)} records verified")


if __name__ == "__main__":
    main()
