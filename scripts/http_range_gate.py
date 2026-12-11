"""Serve a read-only snapshot on loopback and verify bytes over live HTTP/1.1."""
import argparse
from contextlib import closing, contextmanager
from hashlib import sha256
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
from socketserver import TCPServer
import stat
import sys
from threading import Event, Thread

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from build_site import inventory
from media_gate import boxes, check_movie, one, verify_media
from registry import load_registry

MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".mp4": "video/mp4",
    ".pdf": "application/pdf",
    ".json": "application/json",
    ".csv": "text/csv; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


def byte_range(value, total):
    """Return a single inclusive interval. Clamp large positions before converting."""
    matched = re.fullmatch(r"bytes=([0-9]*)-([0-9]*)", value, re.IGNORECASE | re.ASCII)
    if not matched or not total:
        raise ValueError("malformed or unsatisfiable byte range")

    def position(digits):
        significant = digits.lstrip("0") or "0"
        return total if len(significant) > len(str(total)) else int(significant)

    left, right = matched.groups()
    if left:
        start = position(left)
        end = min(position(right), total - 1) if right else total - 1
    else:
        start = max(0, total - position(right))
        end = total - 1
    if start > end:
        raise ValueError("empty byte range")
    return start, end


def read_public(site, name):
    """Do not follow links, even if a component changes after inventory validation."""
    path = Path(name)
    if path.is_absolute() or any(part.startswith(".") for part in path.parts):
        raise ValueError("invalid public name")
    flags = os.O_RDONLY | os.O_NOFOLLOW
    fd = os.open(site, flags | os.O_DIRECTORY)
    try:
        for part in path.parts[:-1]:
            parent, fd = fd, os.open(part, flags | os.O_DIRECTORY, dir_fd=fd)
            os.close(parent)
        with os.fdopen(os.open(path.name, flags | os.O_NONBLOCK, dir_fd=fd), "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError(f"unsafe public file {name}")
            return stream.read()
    finally:
        os.close(fd)


class PreviewServer(ThreadingHTTPServer):
    def server_bind(self):
        # HTTPServer normally does a reverse DNS lookup. Keep the gate offline.
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    disable_nagle_algorithm = True
    timeout = 10

    def handle(self):
        try:
            super().handle()
        except (ConnectionResetError, BrokenPipeError):
            pass  # The browser may abandon a download when a user seeks.

    def log_message(self, *args):
        pass

    def do_GET(self):
        self.respond(True)

    def do_HEAD(self):
        self.respond(False)

    def respond(self, send_body):
        # Match only exact public names. No URL text enters a filesystem operation.
        # Use the raw request target because the base class folds leading slashes.
        target = self.requestline.split()[1].partition("?")[0]
        if target.endswith("/"):
            target += "index.html"
        assets = self.server.assets
        if target not in assets:
            content = assets["/404.html"]
            self.reply(404, content, MIME[".html"], send_body)
            return
        content = assets[target]
        mime = MIME[Path(target).suffix]
        ranges = self.headers.get_all("Range", [])
        if not send_body or not ranges:
            self.reply(200, content, mime, send_body)
            return
        total = len(content)
        try:
            if len(ranges) != 1:
                raise ValueError("expected one Range header")
            start, end = byte_range(ranges[0].strip(), total)
        except ValueError:
            self.reply(416, b"", mime, True, f"bytes */{total}")
            return
        self.reply(206, content[start:end + 1], mime, True, f"bytes {start}-{end}/{total}")

    def reply(self, status, content, mime, send_body, interval=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Accept-Ranges", "bytes")
        if interval is not None:
            self.send_header("Content-Range", interval)
        self.end_headers()
        if send_body:
            self.wfile.write(content)


@contextmanager
def server(site, port=0):
    """Serve only the public subset of the closed site inventory until context exit."""
    public = inventory(site) - {".nojekyll"}
    assets = {"/" + name: read_public(site, name) for name in sorted(public)}
    with PreviewServer(("127.0.0.1", port), Handler) as httpd:
        httpd.assets = assets
        thread = Thread(target=httpd.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        try:
            yield httpd.server_address
        finally:
            httpd.shutdown()
            thread.join()


def check_prefix(prefix, frames):
    """Require a complete faststart movie from the startup response alone."""
    if len(prefix) != 65536:
        raise ValueError("expected 64 KiB startup response")
    top = boxes(prefix, through=b"moov")
    if top[0][0] != b"ftyp" or not one(top, b"ftyp") or any(kind == b"mdat" for kind, _ in top):
        raise ValueError("expected ftyp and moov before mdat in first 64 KiB")
    check_movie(boxes(one(top, b"moov")), frames)


def request(conn, route, status, mime, length, *, method="GET", value=None, interval=None):
    conn.request(method, route, headers={"Range": value} if value else {})
    with conn.getresponse() as reply:
        if reply.version != 11 or reply.status != status:
            raise ValueError(f"{method} {route} expected HTTP/1.1 {status}, got {reply.status}")
        if (reply.getheader("Content-Type") != mime or reply.getheader("Accept-Ranges") != "bytes"
                or reply.getheader("Content-Length") != str(length) or reply.getheader("Transfer-Encoding")):
            raise ValueError(f"incorrect response headers for {route}")
        if reply.getheader("Content-Range") != interval:
            raise ValueError(f"incorrect Content-Range for {route}")
        body = reply.read()
        if len(body) != (0 if method == "HEAD" else length):
            raise ValueError(f"incorrect response size for {route}")
        return body


def check_ranges(conn, record, content):
    route = "/" + record["web_path"]
    total = record["web_bytes"]
    request(conn, route, 200, "video/mp4", total, method="HEAD")
    for value, start, end in (
        ("0-65535", 0, 65535),
        ("524288-557055", 524288, 557055),
        ("-4096", total - 4096, total - 1),
        (f"{total - 2048}-", total - 2048, total - 1),
    ):
        body = request(conn, route, 206, "video/mp4", end - start + 1,
                       value="bytes=" + value, interval=f"bytes {start}-{end}/{total}")
        if body != content[start:end + 1]:
            raise ValueError(f"incorrect bytes for {route} at {value}")
        if start == 0:
            check_prefix(body, record["web_frames"])
    for value in ("999999999-1000000000", "500-100", "-0"):
        request(conn, route, 416, "video/mp4", 0, value="bytes=" + value, interval=f"bytes */{total}")


def check_missing(conn, missing):
    for route in ("/missing-route", "/../AGENTS.md", "/%2e%2e/STATE.md", "/.nojekyll"):
        body = request(conn, route, 404, "text/html; charset=utf-8", len(missing))
        if body != missing:
            raise ValueError(f"unexpected 404 body for {route}")


def verify(root=ROOT):
    site = root / "site"
    public = inventory(site) - {".nojekyll"}
    clips, records = verify_media(root, load_registry(root))
    if len(public) != 74 or len(records) != 8:
        raise ValueError("unexpected public inventory")
    with server(site) as address, closing(HTTPConnection(*address, timeout=10)) as conn:
        for name in sorted(public):
            route = ("/" + name).removesuffix("index.html")
            expected = read_public(site, name)
            body = request(conn, route, 200, MIME[Path(name).suffix], len(expected))
            if sha256(body).digest() != sha256(expected).digest():
                raise ValueError(f"response digest mismatch for {route}")
        for record in records.values():
            check_ranges(conn, record, clips[record["web_path"]])
        check_missing(conn, read_public(site, "404.html"))
    return {"http_routes_verified": len(public), "range_videos_verified": len(records)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true", help="keep a local preview running")
    parser.add_argument("--port", type=int, default=8000, help="preview port (default 8000)")
    args = parser.parse_args()
    if args.serve:
        with server(ROOT / "site", args.port) as (host, port):
            print(f"Preview at http://{host}:{port}/", flush=True)
            try:
                Event().wait()
            except KeyboardInterrupt:
                return
    else:
        print(json.dumps(verify(), sort_keys=True))
        print("HTTP RANGE GATES PASS")


if __name__ == "__main__":
    try:
        main()
    except (OSError, HTTPException, ValueError) as exc:
        sys.exit(f"HTTP verification failed — {exc}")
