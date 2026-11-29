import os
import subprocess
import sys
import threading
from collections.abc import Sequence
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import cast

from motif.viewer.page import viewer_html

PAGE_PATH = "/index.html"
MANIFEST_PATH = "/manifest.json"
VIEWER_URL = f"{PAGE_PATH}?manifest=manifest.json&watch=1"
IGNORED_DIRECTORIES = frozenset({"__pycache__", "node_modules", "site-packages", "venv"})
GENERATION_TIMEOUT_SECONDS = 60
LOOPBACK_NAMES = frozenset({"127.0.0.1", "localhost", "[::1]", "::1"})
WILDCARD_BINDINGS = frozenset({"", "0.0.0.0", "::"})

Signature = tuple[tuple[str, int, int], ...]


def source_signature(root: Path) -> Signature:
    entries: list[tuple[str, int, int]] = []
    for directory, subdirectories, names in os.walk(root):
        subdirectories[:] = sorted(
            name
            for name in subdirectories
            if not name.startswith(".") and name not in IGNORED_DIRECTORIES
        )
        for name in sorted(names):
            if not name.endswith(".py"):
                continue
            path = Path(directory, name)
            try:
                status = path.stat()
            except OSError:
                continue
            entries.append((path.as_posix(), status.st_mtime_ns, status.st_size))
    return tuple(entries)


class ManifestSource:
    def __init__(self, references: Sequence[str], root: Path, version: str | None) -> None:
        self.references = tuple(references)
        self.root = root
        self.version = version
        self._lock = threading.Lock()
        self._signature: Signature | None = None
        self._response = (HTTPStatus.SERVICE_UNAVAILABLE, b"")

    def current(self) -> tuple[HTTPStatus, bytes]:
        with self._lock:
            signature = source_signature(self.root)
            if signature != self._signature:
                self._response = self._generate()
                self._signature = signature
            return self._response

    def _generate(self) -> tuple[HTTPStatus, bytes]:
        command = [sys.executable, "-m", "motif.viewer", "manifest", *self.references]
        if self.version is not None:
            command += ["--version", self.version]
        try:
            completed = subprocess.run(
                command,
                cwd=self.root,
                capture_output=True,
                timeout=GENERATION_TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired:
            reason = (
                f"motif/viewer/server.py: manifest: timed out after {GENERATION_TIMEOUT_SECONDS}s"
            )
            return HTTPStatus.INTERNAL_SERVER_ERROR, reason.encode()
        if completed.returncode != 0:
            return HTTPStatus.INTERNAL_SERVER_ERROR, completed.stderr.strip()
        return HTTPStatus.OK, completed.stdout


def host_header_name(name: str) -> str:
    return f"[{name}]" if ":" in name and not name.startswith("[") else name


def allowed_host_names(bound_host: str, extra: Sequence[str]) -> frozenset[str]:
    names = {host_header_name(name).lower() for name in LOOPBACK_NAMES | set(extra)}
    if bound_host not in WILDCARD_BINDINGS:
        names.add(host_header_name(bound_host).lower())
    return frozenset(names)


def make_server(
    source: ManifestSource, host: str, port: int, allowed_hosts: Sequence[str] = ()
) -> ThreadingHTTPServer:
    page = viewer_html().encode("utf-8")
    names = allowed_host_names(host, allowed_hosts)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            presented = (self.headers.get("Host") or "").lower()
            served_port = cast(ThreadingHTTPServer, self.server).server_port
            if presented not in {f"{name}:{served_port}" for name in names}:
                self._reply(
                    HTTPStatus.FORBIDDEN,
                    "text/plain; charset=utf-8",
                    f"motif/viewer/server.py: host: {presented!r} is not an allowed Host".encode(),
                )
                return
            path = self.path.split("?", 1)[0]
            if path == "/":
                self.send_response(HTTPStatus.FOUND)
                self.send_header("Location", VIEWER_URL)
                self.send_header("Content-Length", "0")
                self.end_headers()
            elif path == PAGE_PATH:
                self._reply(HTTPStatus.OK, "text/html; charset=utf-8", page)
            elif path == MANIFEST_PATH:
                status, body = source.current()
                kind = "application/json" if status is HTTPStatus.OK else "text/plain"
                self._reply(status, f"{kind}; charset=utf-8", body)
            else:
                self._reply(HTTPStatus.NOT_FOUND, "text/plain; charset=utf-8", b"not found")

        def _reply(self, status: HTTPStatus, content_type: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            return

    return ThreadingHTTPServer((host, port), Handler)
