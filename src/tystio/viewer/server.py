import json
import os
import secrets
import subprocess
import sys
import threading
from collections.abc import Sequence
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlencode

from tystio.viewer.page import viewer_html
from tystio.viewer.schema import RunContractError, validate_run_request, validate_run_response

__all__ = [
    "LOOPBACK_NAMES",
    "RUN_TOKEN_HEADER",
    "ManifestSource",
    "RunCommand",
    "make_server",
    "manifest_command",
    "viewer_url",
]

PAGE_PATH = "/index.html"
MANIFEST_PATH = "/manifest.json"
RUN_PATH = "/run"
VIEWER_URL = f"{PAGE_PATH}?manifest=manifest.json&watch=1"
RUN_TOKEN_HEADER = "X-Tystio-Run-Token"
IGNORED_DIRECTORIES = frozenset({"__pycache__", "node_modules", "site-packages", "venv"})
GENERATION_TIMEOUT_SECONDS = 60
RUN_TIMEOUT_SECONDS = 300.0
RUN_REQUEST_LIMIT_BYTES = 1 << 20
RUN_RESPONSE_LIMIT_BYTES = 4 << 20
FAILURE_DETAIL_CHARS = 2000
LOOPBACK_NAMES = frozenset({"127.0.0.1", "localhost", "[::1]", "::1"})
WILDCARD_BINDINGS = frozenset({"", "0.0.0.0", "::"})
PLAIN_TEXT = "text/plain; charset=utf-8"
JSON_TEXT = "application/json; charset=utf-8"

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


def manifest_command(
    references: Sequence[str], version: str | None = None, *, all_functions: bool = False
) -> list[str]:
    command = [sys.executable, "-m", "tystio.viewer", "manifest", *references]
    if version is not None:
        command += ["--version", version]
    if all_functions:
        command.append("--all-functions")
    return command


def _tail(data: bytes) -> str:
    return data.decode("utf-8", errors="replace").strip()[-FAILURE_DETAIL_CHARS:]


class ManifestSource:
    def __init__(self, command: Sequence[str], root: Path) -> None:
        self.command = tuple(command)
        self.root = root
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
        try:
            completed = subprocess.run(
                self.command,
                cwd=self.root,
                capture_output=True,
                timeout=GENERATION_TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired:
            reason = (
                f"tystio/viewer/server.py: manifest: timed out after {GENERATION_TIMEOUT_SECONDS}s"
            )
            return HTTPStatus.INTERNAL_SERVER_ERROR, reason.encode()
        except OSError as error:
            reason = f"tystio/viewer/server.py: manifest: {self.command[0]}: {error.strerror}"
            return HTTPStatus.INTERNAL_SERVER_ERROR, reason.encode()
        if completed.returncode != 0:
            return HTTPStatus.INTERNAL_SERVER_ERROR, completed.stderr.strip()
        return HTTPStatus.OK, completed.stdout


class RunCommand:
    def __init__(
        self, command: Sequence[str], root: Path, timeout: float = RUN_TIMEOUT_SECONDS
    ) -> None:
        if timeout <= 0:
            raise ValueError("tystio/viewer/server.py: run: timeout: must be positive")
        self.command = tuple(command)
        self.root = root
        self.timeout = timeout
        self.token = secrets.token_urlsafe(24)
        self._lock = threading.Lock()

    @property
    def busy(self) -> bool:
        return self._lock.locked()

    def run(self, request: Any) -> tuple[HTTPStatus, bytes]:
        try:
            validate_run_request(request)
        except RunContractError as error:
            return HTTPStatus.BAD_REQUEST, str(error).encode()
        if not self._lock.acquire(blocking=False):
            reason = "tystio/viewer/server.py: run: another run is in progress"
            return HTTPStatus.CONFLICT, reason.encode()
        try:
            return self._invoke(request)
        finally:
            self._lock.release()

    def _invoke(self, request: dict[str, Any]) -> tuple[HTTPStatus, bytes]:
        try:
            completed = subprocess.run(
                self.command,
                cwd=self.root,
                input=json.dumps(request, ensure_ascii=False).encode("utf-8"),
                capture_output=True,
                timeout=self.timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            reason = f"tystio/viewer/server.py: run: timed out after {self.timeout:g}s"
            return HTTPStatus.GATEWAY_TIMEOUT, reason.encode()
        except OSError as error:
            reason = f"tystio/viewer/server.py: run: {self.command[0]}: {error.strerror}"
            return HTTPStatus.BAD_GATEWAY, reason.encode()
        if len(completed.stdout) > RUN_RESPONSE_LIMIT_BYTES:
            reason = (
                f"tystio/viewer/server.py: run: response exceeds {RUN_RESPONSE_LIMIT_BYTES} bytes"
            )
            return HTTPStatus.BAD_GATEWAY, reason.encode()
        try:
            response = json.loads(completed.stdout)
            validate_run_response(response)
        except (ValueError, RunContractError) as error:
            detail = _tail(completed.stderr) or str(error)
            reason = (
                f"tystio/viewer/server.py: run: exit code {completed.returncode}, "
                f"no valid response: {detail}"
            )
            return HTTPStatus.BAD_GATEWAY, reason.encode()
        return HTTPStatus.OK, json.dumps(response, ensure_ascii=False).encode("utf-8")


def viewer_url(runner: RunCommand | None = None) -> str:
    if runner is None:
        return VIEWER_URL
    return f"{VIEWER_URL}&{urlencode({'run': RUN_PATH.lstrip('/'), 'token': runner.token})}"


def host_header_name(name: str) -> str:
    return f"[{name}]" if ":" in name and not name.startswith("[") else name


def allowed_host_names(bound_host: str, extra: Sequence[str]) -> frozenset[str]:
    names = {host_header_name(name).lower() for name in LOOPBACK_NAMES | set(extra)}
    if bound_host not in WILDCARD_BINDINGS:
        names.add(host_header_name(bound_host).lower())
    return frozenset(names)


def make_server(
    source: ManifestSource,
    host: str,
    port: int,
    allowed_hosts: Sequence[str] = (),
    runner: RunCommand | None = None,
) -> ThreadingHTTPServer:
    page = viewer_html().encode("utf-8")
    names = allowed_host_names(host, allowed_hosts)
    landing = viewer_url(runner)

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if not self._host_allowed():
                return
            path = self.path.split("?", 1)[0]
            if path == "/":
                self.send_response(HTTPStatus.FOUND)
                self.send_header("Location", landing)
                self.send_header("Content-Length", "0")
                self.end_headers()
            elif path == PAGE_PATH:
                self._reply(HTTPStatus.OK, "text/html; charset=utf-8", page)
            elif path == MANIFEST_PATH:
                status, body = source.current()
                self._reply(status, JSON_TEXT if status is HTTPStatus.OK else PLAIN_TEXT, body)
            else:
                self._reply(HTTPStatus.NOT_FOUND, PLAIN_TEXT, b"not found")

        def do_POST(self) -> None:
            if not self._host_allowed():
                return
            if runner is None or self.path.split("?", 1)[0] != RUN_PATH:
                self._reply(HTTPStatus.NOT_FOUND, PLAIN_TEXT, b"not found")
                return
            refusal = self._run_refusal(runner)
            if refusal is not None:
                self._reply(refusal[0], PLAIN_TEXT, f"tystio/viewer/server.py: run: {refusal[1]}")
                return
            length = int(self.headers["Content-Length"])
            try:
                request = json.loads(self.rfile.read(length))
            except ValueError as error:
                reason = f"tystio/viewer/server.py: run: body is not JSON: {error}"
                self._reply(HTTPStatus.BAD_REQUEST, PLAIN_TEXT, reason.encode())
                return
            status, body = runner.run(request)
            self._reply(status, JSON_TEXT if status is HTTPStatus.OK else PLAIN_TEXT, body)

        def _host_allowed(self) -> bool:
            presented = (self.headers.get("Host") or "").lower()
            served_port = cast(ThreadingHTTPServer, self.server).server_port
            if presented in {f"{name}:{served_port}" for name in names}:
                return True
            self._reply(
                HTTPStatus.FORBIDDEN,
                PLAIN_TEXT,
                f"tystio/viewer/server.py: host: {presented!r} is not an allowed Host".encode(),
            )
            return False

        def _run_refusal(self, runner: RunCommand) -> tuple[HTTPStatus, str] | None:
            origin = self.headers.get("Origin")
            expected = f"http://{self.headers.get('Host')}".lower()
            if origin is None or origin.lower() != expected:
                return HTTPStatus.FORBIDDEN, f"origin {origin!r} is not this viewer"
            if not secrets.compare_digest(self.headers.get(RUN_TOKEN_HEADER, ""), runner.token):
                return HTTPStatus.FORBIDDEN, f"{RUN_TOKEN_HEADER} does not match"
            content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip()
            if content_type.lower() != "application/json":
                return HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Content-Type must be application/json"
            length = self.headers.get("Content-Length", "")
            if not length.isdigit():
                return HTTPStatus.LENGTH_REQUIRED, "Content-Length is required"
            if int(length) > RUN_REQUEST_LIMIT_BYTES:
                return (
                    HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                    f"body exceeds {RUN_REQUEST_LIMIT_BYTES} bytes",
                )
            return None

        def _reply(self, status: HTTPStatus, content_type: str, body: bytes | str) -> None:
            data = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, format: str, *args: object) -> None:
            return

    return ThreadingHTTPServer((host, port), Handler)
