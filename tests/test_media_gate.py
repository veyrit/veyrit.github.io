"""Exercise real MP4 structures separately from file and manifest identity."""
from hashlib import sha256
import json
import struct
from unittest.mock import patch

from support import SiteTest
from media_gate import boxes, verify_media, verify_mp4
from registry import load_registry


class MediaTests(SiteTest):
    def setUp(self):
        super().setUp()
        self.projects = load_registry(self.root)
        self.path = self.root / "data/media_manifest.json"
        self.data = json.loads(self.path.read_bytes())
        self.record = self.data["media"][0]
        self.clip = self.site / self.record["web_path"]
        self.frames = self.record["web_frames"]

    def write_manifest(self):
        self.path.write_text(json.dumps(self.data), encoding="utf-8")

    def altered_clip(self, payload, message):
        # Recompute the manifest values so only the structural parser can catch this edit.
        self.clip.write_bytes(payload)
        self.record.update(web_bytes=len(payload), web_sha256=sha256(payload).hexdigest())
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, message):
            verify_media(self.root, self.projects)

    def test_all_clips_offline(self):
        with patch("subprocess.Popen", side_effect=AssertionError("external program")):
            files, records = verify_media(self.root, self.projects)
        self.assertEqual(len(files), 8)
        self.assertEqual(list(records), [p["slug"] for p in self.projects])
        self.assertEqual([r["web_frames"] for r in records.values()], [1559, 1561] + [1560]*6)
        self.assertEqual([r["transform"] for r in records.values()],
                         ["lossless_faststart_remux"]*3 + ["h264_high_yuv420p_faststart_transcode"]*4
                         + ["lossless_faststart_remux"])

    def test_faststart(self):
        atoms = {tag: struct.pack(">I4s", len(body) + 8, tag) + body
                 for tag, body in boxes(self.clip.read_bytes())}
        self.altered_clip(atoms[b"ftyp"] + atoms[b"mdat"] + atoms[b"moov"], "faststart")

    def test_profile(self):
        payload = bytearray(self.clip.read_bytes())
        payload[payload.index(b"avcC") + 5] = 244
        self.altered_clip(payload, "High profile 100")

    def test_dimensions(self):
        payload = bytearray(self.clip.read_bytes())
        # Skip the ftyp compatibility list and find the visual sample description.
        start = payload.index(b"avc1", payload.index(b"stsd")) + 4
        self.assertEqual(struct.unpack_from(">HH", payload, start + 24), (1920, 1200))
        struct.pack_into(">HH", payload, start + 24, 1920, 1080)
        self.altered_clip(payload, "dimensions")

    def test_large_box(self):
        payload = self.clip.read_bytes()
        length, = struct.unpack_from(">I", payload)
        changed = struct.pack(">I4sQ", 1, b"ftyp", length + 8) + payload[8:]
        verify_mp4(changed, self.frames)

    def test_invalid_extents(self):
        for bad in (b"x", b"\0\0\0\1moov", struct.pack(">I4s", 7, b"mdat"),
                    struct.pack(">I4sQ", 1, b"avcC", 15), struct.pack(">I4sQ", 1, b"mdat", 2**40)):
            with self.subTest(box=bad), self.assertRaises(ValueError):
                boxes(bad)

    def test_nested_entry_required(self):
        payload = self.clip.read_bytes()
        for box in (b"trak", b"mdia", b"stbl", b"stsd", b"avcC"):
            with self.subTest(box=box), self.assertRaises(ValueError):
                verify_mp4(payload.replace(box, b"skip", 1) + b"\0\0\0\x0cfree" + box, self.frames)

    def test_video_timing(self):
        with self.assertRaisesRegex(ValueError, "timing"):
            verify_mp4(self.clip.read_bytes(), self.frames + 1)

    def test_media_digest(self):
        self.record["web_sha256"] = "0" * 64
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "web digest"):
            verify_media(self.root, self.projects)

    def test_payload_tamper(self):
        data = bytearray(self.clip.read_bytes())
        data[-5] ^= 1
        self.clip.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "web digest"):
            verify_media(self.root, self.projects)

    def test_source_and_web_metadata(self):
        for field, bad in (("source_filename", "other.mp4"), ("source_sha256", "4"*64),
                           ("source_faststart", 0), ("web_faststart", 1), ("web_frames", 1560),
                           ("web_profile", "High 4:4:4 Predictive"), ("web_avc_profile_idc", 244),
                           ("web_bytes", 1), ("web_path", "../../other.mp4"), ("transform", "copy")):
            with self.subTest(field=field):
                original = self.record[field]
                self.record[field] = bad
                self.write_manifest()
                with self.assertRaisesRegex(ValueError, field):
                    verify_media(self.root, self.projects)
                self.record[field] = original

    def test_manifest_structure(self):
        original = self.path.read_text()
        for bad in ("{}", original.replace('"media":', '"media": [], "media":'),
                    json.dumps({"media": self.data["media"][:-1]}),
                    json.dumps({"media": self.data["media"][::-1]})):
            with self.assertRaises(ValueError):
                self.path.write_text(bad)
                verify_media(self.root, self.projects)

    def test_transform_follows_source_profile(self):
        for index, wrong in ((7, "h264_high_yuv420p_faststart_transcode"), (6, "lossless_faststart_remux")):
            with self.subTest(slug=self.projects[index]["slug"]):
                saved = self.data["media"][index]["transform"]
                self.data["media"][index]["transform"] = wrong
                self.write_manifest()
                try:
                    with self.assertRaisesRegex(ValueError, "transform"):
                        verify_media(self.root, self.projects)
                finally:
                    self.data["media"][index]["transform"] = saved
                    self.write_manifest()
        projects = json.loads(json.dumps(self.projects))
        projects[7]["release_mp4_profile"] = "Baseline"
        self.data["media"][7]["source_profile"] = "Baseline"
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "unsupported source profile"):
            verify_media(self.root, projects)
