"""Read the constrained, non-fragmented ISO BMFF format emitted by build_media."""
from hashlib import sha256
import json
import re
from struct import unpack_from

from registry import unique


def boxes(payload, *, through=None):
    """Return bounded child payloads as views. Never search media bytes for atom names."""
    view = memoryview(payload)
    start = 0
    result = []
    while start < len(view):
        remaining = len(view) - start
        if remaining < 8:
            raise ValueError("truncated box header")
        length, kind = unpack_from(">I4s", view, start)
        header = 8
        if length == 1:
            if remaining < 16:
                raise ValueError("truncated largesize")
            length, = unpack_from(">Q", view, start + 8)
            header = 16
        elif length == 0:
            if through is not None:
                raise ValueError("box ending at EOF cannot be verified from a prefix")
            length = remaining
        if length < header or length > remaining:
            raise ValueError(f"invalid {kind!r} extent")
        result.append((kind, view[start + header:start + length]))
        if kind == through:
            break  # The bytes following a complete moov may contain only part of mdat.
        start += length
    return result


def one(children, kind):
    hits = [body for tag, body in children if tag == kind]
    if len(hits) != 1:
        raise ValueError(f"expected one {kind!r} box")
    return hits[0]


def check_video(entry, stbl, mdhd, frames):
    if len(entry) < 78:
        raise ValueError("short avc1 visual sample entry")
    if unpack_from(">HH", entry, 24) != (1920, 1200):
        raise ValueError("incorrect avc1 dimensions")
    config = one(boxes(entry[78:]), b"avcC")
    if len(config) < 11 or config[0] != 1:
        raise ValueError("invalid AVC configuration")
    if config[1] != 100:
        raise ValueError("expected AVC High profile 100")
    # Validate the first sequence parameter set in addition to the avcC profile.
    size, = unpack_from(">H", config, 6)
    if (not config[5] & 31 or size < 4 or size + 8 > len(config)
            or config[8] & 31 != 7 or config[9] != 100):
        raise ValueError("invalid AVC sequence parameter set")
    if not mdhd or mdhd[0] not in (0, 1):
        raise ValueError("unsupported media header")
    offset = 20 if mdhd[0] else 12
    if len(mdhd) < offset + 4:
        raise ValueError("truncated media timescale")
    scale, = unpack_from(">I", mdhd, offset)
    stts = one(stbl, b"stts")
    if len(stts) != 16 or unpack_from(">II", stts, 4) != (1, frames):
        raise ValueError("unexpected video timing entries")
    delta, = unpack_from(">I", stts, 12)
    if not scale or scale != 30 * delta:
        raise ValueError("expected 30 frames per second")
    stsz = one(stbl, b"stsz")
    if len(stsz) < 12 or unpack_from(">I", stsz, 8)[0] != frames:
        raise ValueError("video sample count mismatch")
    return unpack_from(">HH", entry, 24)


def verify_mp4(content, frames):
    top = boxes(content)
    kinds = [tag for tag, _ in top]
    if not one(top, b"ftyp") or kinds[0] != b"ftyp" or not one(top, b"mdat"):
        raise ValueError("invalid MP4 container")
    movie = boxes(one(top, b"moov"))
    if kinds.index(b"moov") >= kinds.index(b"mdat"):
        raise ValueError("faststart requires moov before mdat")
    return check_movie(movie, frames)


def check_movie(movie, frames):
    """Validate the complete metadata tree without requiring media samples."""
    tracks = []
    for tag, track in movie:
        if tag != b"trak":
            continue
        media = boxes(one(boxes(track), b"mdia"))
        handler = bytes(one(media, b"hdlr")[8:12])
        tracks.append(handler)
        info = boxes(one(media, b"minf"))
        stbl = boxes(one(info, b"stbl"))
        descriptions = one(stbl, b"stsd")
        if descriptions[:8] != b"\0\0\0\0\0\0\0\1":
            raise ValueError("expected a single sample description")
        entries = boxes(descriptions[8:])
        if len(entries) != 1:
            raise ValueError("unexpected sample description count")
        if handler == b"vide":
            dimensions = check_video(one(entries, b"avc1"), stbl, one(media, b"mdhd"), frames)
        elif handler == b"soun":
            one(entries, b"mp4a")
    if sorted(tracks) != [b"soun", b"vide"]:
        raise ValueError("expected one video and one audio track")
    return dimensions


def media_path(slug):
    return f"assets/media/{slug}/walkthrough-web.mp4"


def verify_record(record, p, content):
    slug = p["slug"]
    release = p["release_mp4_filename"]
    profile = p["release_mp4_profile"]
    if profile == "High":
        expected_transform = "lossless_faststart_remux"
    elif profile == "High 4:4:4 Predictive":
        expected_transform = "h264_high_yuv420p_faststart_transcode"
    else:
        raise ValueError(f"{slug} unsupported source profile")
    # The local dashboard take and its GitHub asset have different names but identical bytes.
    local = "ops-dashboard-walkthrough.mp4" if slug == "ops-pipeline-dashboard" else release
    expected = dict(slug=slug, source_filename=local, release_filename=release,
                    source_bytes=p["release_mp4_bytes"], source_sha256=p["release_mp4_sha256"],
                    source_profile=profile, source_faststart=p["release_mp4_faststart"],
                    web_path=media_path(slug), web_bytes=len(content), web_profile="High",
                    web_avc_profile_idc=100, web_pix_fmt="yuv420p", web_width=1920, web_height=1200,
                    web_frames=p["release_mp4_frames"], web_duration_s=p["release_mp4_duration_s"],
                    web_faststart=True, transform=expected_transform)
    if not isinstance(record, dict) or set(record) != set(expected) | {"web_sha256"}:
        raise ValueError(f"{slug} invalid media record")
    for key, value in expected.items():
        if type(record[key]) is not type(value) or record[key] != value:
            raise ValueError(f"{slug} incorrect {key}")
    if not isinstance(record["web_sha256"], str) or not re.fullmatch("[0-9a-f]{64}", record["web_sha256"]):
        raise ValueError("malformed web digest")
    if sha256(content).hexdigest() != record["web_sha256"]:
        raise ValueError(f"{slug} web digest mismatch")
    verify_mp4(content, record["web_frames"])


def verify_media(root, projects):
    path = root / "data/media_manifest.json"
    if path.is_symlink() or not path.is_file():
        raise ValueError("unsafe media manifest")
    manifest = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    if (not isinstance(manifest, dict) or set(manifest) != {"media"}
            or not isinstance(manifest["media"], list) or len(manifest["media"]) != 8):
        raise ValueError("expected eight media records")
    files, records = {}, {}
    for p, record in zip(projects, manifest["media"], strict=True):
        name = media_path(p["slug"])
        content = (root / "site" / name).read_bytes()
        verify_record(record, p, content)
        files[name] = content
        records[p["slug"]] = record
    return files, records
