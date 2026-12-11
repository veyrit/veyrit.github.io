"""Exercise loopback responses, including independently damaged server replies."""
from contextlib import closing
from http.client import HTTPConnection
import json
import struct
from unittest.mock import patch

from support import SiteTest
from http_range_gate import Handler, byte_range, check_missing, check_prefix, check_ranges, server, verify


class HttpTests(SiteTest):
    def setUp(self):
        super().setUp()
        self.record = json.loads((self.root / "data/media_manifest.json").read_bytes())["media"][0]
        self.clip = self.site / self.record["web_path"]
        self.content = self.clip.read_bytes()
        self.url = "/" + self.record["web_path"]

    def connection(self):
        host, port = self.enterContext(server(self.site))
        self.assertEqual(host, "127.0.0.1")
        self.assertGreater(port, 0)
        return self.enterContext(closing(HTTPConnection(host, port, timeout=5)))

    def test_all_routes(self):
        self.assertEqual(verify(self.root), {"http_routes_verified": 74, "range_videos_verified": 8})

    def test_indexes_and_mime(self):
        conn = self.connection()
        folder = "/case-studies/reconciliation-engine/"
        for route, file, mime in (
            ("/", "index.html", "text/html; charset=utf-8"),
            (folder, folder[1:] + "index.html", "text/html; charset=utf-8"),
            ("/assets/style.css?v=1", "assets/style.css", "text/css; charset=utf-8"),
            ("/assets/mark.svg", "assets/mark.svg", "image/svg+xml"),
            ("/assets/evidence/zero-trust-mcp/after.png", "assets/evidence/zero-trust-mcp/after.png", "image/png"),
        ):
            with self.subTest(route=route):
                conn.request("GET", route)
                with conn.getresponse() as reply:
                    self.assertEqual((reply.status, reply.version), (200, 11))
                    self.assertEqual(reply.getheader("Content-Type"), mime)
                    self.assertEqual(reply.getheader("Accept-Ranges"), "bytes")
                    self.assertEqual(reply.read(), (self.site / file).read_bytes())

    def test_sample_mime(self):
        conn = self.connection()
        for name, mime in (
            ("executive-reporting-engine/executive-pack.pdf", "application/pdf"),
            ("reconciliation-engine/manifest.json", "application/json"),
            ("data-cleaner-scrambler/scrambled.csv", "text/csv; charset=utf-8"),
            ("invoice-extraction-pipeline/subtotal-mismatch.txt", "text/plain; charset=utf-8"),
            ("data-qa-harness/summary.md", "text/markdown; charset=utf-8"),
            ("data-cleaner-scrambler/workbook.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        ):
            with self.subTest(name=name):
                conn.request("HEAD", "/assets/samples/" + name)
                with conn.getresponse() as reply:
                    self.assertEqual(reply.status, 200)
                    self.assertEqual(reply.getheader("Content-Type"), mime)
                    self.assertEqual(reply.read(), b"")

    def test_partial_bytes(self):
        conn = self.connection()
        total = len(self.content)
        for value, start, end in (("0-0", 0, 0), ("65535-65536", 65535, 65536),
                                  ("-1", total - 1, total - 1), (f"{total - 3}-", total - 3, total - 1),
                                  (f"{total - 1}-{total + 1}", total - 1, total - 1)):
            with self.subTest(value=value):
                conn.request("GET", self.url, headers={"Range": "bytes=" + value})
                with conn.getresponse() as reply:
                    self.assertEqual(reply.status, 206)
                    self.assertEqual(reply.getheader("Content-Type"), "video/mp4")
                    self.assertEqual(reply.getheader("Content-Length"), str(end - start + 1))
                    self.assertEqual(reply.getheader("Content-Range"), f"bytes {start}-{end}/{total}")
                    self.assertEqual(reply.read(), self.content[start:end + 1])

    def test_range_boundaries(self):
        self.assertEqual(byte_range("BYTES=-1000", 5), (0, 4))
        self.assertEqual(byte_range("bytes=00001-" + "9" * 5000, 5), (1, 4))
        self.assertEqual(byte_range("bytes=-" + "9" * 5000, 5), (0, 4))
        with self.assertRaises(ValueError):
            byte_range("bytes=" + "9" * 5000 + "-", 5)
        with self.assertRaises(ValueError):
            byte_range("bytes=0-", 0)

    def test_unsatisfiable(self):
        conn = self.connection()
        total = len(self.content)
        for value in ("bytes=999999999-1000000000", "bytes=500-100", "bytes=-0", f"bytes={total}-",
                      "bytes=0-2,4-7", "bytes=-", "bytes=", "bytes=1 - 2", "bytes=+1-2", "bytes=x-3"):
            with self.subTest(value=value):
                conn.request("GET", self.url, headers={"Range": value})
                with conn.getresponse() as reply:
                    self.assertEqual(reply.status, 416)
                    self.assertEqual(reply.getheader("Content-Range"), f"bytes */{total}")
                    self.assertEqual(reply.getheader("Content-Length"), "0")
                    self.assertEqual(reply.read(), b"")

    def test_duplicate_range(self):
        conn = self.connection()
        conn.putrequest("GET", self.url)
        conn.putheader("Range", "bytes=0-4")
        conn.putheader("Range", "bytes=5-7")
        conn.endheaders()
        with conn.getresponse() as reply:
            self.assertEqual(reply.status, 416)
            self.assertEqual(reply.read(), b"")

    def test_content_range(self):
        conn = self.connection()
        reply = Handler.reply

        def wrong_interval(handler, status, content, mime, send_body, interval=None):
            if status == 206:
                interval = f"bytes 0-65534/{len(self.content)}"
            reply(handler, status, content, mime, send_body, interval)

        with patch.object(Handler, "reply", wrong_interval), self.assertRaisesRegex(ValueError, "Content-Range"):
            check_ranges(conn, self.record, self.content)

    def test_late_moov(self):
        # Preserve every movie byte but move the end of the atom beyond 64 KiB.
        length, = struct.unpack_from(">I", self.content)
        free = struct.pack(">I4s", 32768, b"free") + bytes(32768 - 8)
        delayed = self.content[:length] + free + self.content[length:]
        self.clip.write_bytes(delayed)
        with self.assertRaisesRegex(ValueError, "moov"):
            check_ranges(self.connection(), self.record | {"web_bytes": len(delayed)}, delayed)

    def test_damaged_metadata(self):
        prefix = self.content[:65536]
        frames = self.record["web_frames"]
        check_prefix(prefix, frames)
        config = prefix.index(b"avcC") + 4
        entry = prefix.index(b"avc1", prefix.index(b"stsd")) + 4
        for offset, message in ((config + 1, "High profile"), (config + 9, "parameter set"),
                                (entry + 24, "dimensions"), (prefix.index(b"stts") + 19, "30 frames"),
                                (prefix.index(b"stsz") + 15, "sample count")):
            with self.subTest(offset=offset):
                data = bytearray(prefix)
                data[offset] ^= 1
                with self.assertRaisesRegex(ValueError, message):
                    check_prefix(data, frames)
        with self.assertRaisesRegex(ValueError, "timing"):
            check_prefix(prefix, frames + 1)

    def test_traversal_body(self):
        conn = self.connection()
        missing = (self.site / "404.html").read_bytes()
        reply = Handler.reply

        def wrong_body(handler, status, content, mime, send_body, interval=None):
            if handler.path == "/%2e%2e/STATE.md":
                content = b"x" * len(content)
            reply(handler, status, content, mime, send_body, interval)

        with patch.object(Handler, "reply", wrong_body), self.assertRaisesRegex(ValueError, "404 body"):
            check_missing(conn, missing)

    def test_strict_public_paths(self):
        conn = self.connection()
        missing = (self.site / "404.html").read_bytes()
        for target in ("/../AGENTS.md", "/%2e%2e/STATE.md", "/.nojekyll", "/assets/../index.html",
                       "/.git/config", "/%252e%252e/index.html", "/%00", "//index.html", "/assets//mark.svg"):
            with self.subTest(target=target):
                conn.request("GET", target)
                with conn.getresponse() as reply:
                    self.assertEqual(reply.status, 404)
                    self.assertEqual(reply.read(), missing)

    def test_symlink(self):
        path = self.site / "assets/style.css"
        path.unlink()
        path.symlink_to(self.root / "data/media_manifest.json")
        with self.assertRaisesRegex(ValueError, "symlink"):
            self.connection()
