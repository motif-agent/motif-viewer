import http.client
import os
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from http import HTTPStatus
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from motif.viewer import viewer_html
from motif.viewer.server import VIEWER_URL, ManifestSource, make_server, source_signature

APP = """
from motif.viewer import agent, step


@step
def {step}(question):
    return question


@agent
def rag(question):
    return {step}(question)
"""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: object, **kwargs: object) -> None:
        return None


def write_app(directory: Path, step_name: str) -> None:
    path = directory / "served_app.py"
    path.write_text(APP.format(step=step_name), encoding="utf-8")
    status = path.stat()
    os.utime(path, ns=(status.st_atime_ns, status.st_mtime_ns + 1_000_000_000))


@pytest.fixture
def served(tmp_path: Path) -> Iterator[tuple[str, Path]]:
    write_app(tmp_path, "first")
    server: ThreadingHTTPServer = make_server(
        ManifestSource(["served_app:rag"], tmp_path, None), "127.0.0.1", 0
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    yield f"http://{host!s}:{port}", tmp_path
    server.shutdown()
    server.server_close()


def fetch(url: str) -> tuple[int, str, str]:
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(url, timeout=30) as response:
            return (
                response.status,
                response.headers.get("Content-Type", ""),
                response.read().decode(),
            )
    except urllib.error.HTTPError as error:
        return error.code, error.headers.get("Location") or "", error.read().decode()


def test_the_root_redirects_to_the_watching_viewer(served: tuple[str, Path]) -> None:
    base, _ = served
    assert fetch(f"{base}/") == (HTTPStatus.FOUND, VIEWER_URL, "")


def test_the_page_is_the_packaged_viewer(served: tuple[str, Path]) -> None:
    base, _ = served
    status, content_type, body = fetch(f"{base}/index.html?manifest=manifest.json&watch=1")
    assert status == HTTPStatus.OK
    assert content_type.startswith("text/html")
    assert body == viewer_html()


def test_the_manifest_is_rebuilt_after_a_source_file_changes(served: tuple[str, Path]) -> None:
    base, directory = served
    assert '"served_app.first"' in fetch(f"{base}/manifest.json")[2]
    write_app(directory, "second")
    status, content_type, body = fetch(f"{base}/manifest.json")
    assert status == HTTPStatus.OK
    assert content_type.startswith("application/json")
    assert '"served_app.second"' in body and '"served_app.first"' not in body


def test_a_broken_source_file_is_reported_and_then_recovers(served: tuple[str, Path]) -> None:
    base, directory = served
    (directory / "served_app.py").write_text("def rag(:\n", encoding="utf-8")
    status, _, body = fetch(f"{base}/manifest.json")
    assert status == HTTPStatus.INTERNAL_SERVER_ERROR
    assert "SyntaxError" in body
    write_app(directory, "fixed")
    assert '"served_app.fixed"' in fetch(f"{base}/manifest.json")[2]


def test_other_paths_are_not_served(served: tuple[str, Path]) -> None:
    base, _ = served
    assert fetch(f"{base}/served_app.py")[0] == HTTPStatus.NOT_FOUND


def test_the_signature_tracks_python_files_outside_hidden_and_cache_directories(
    tmp_path: Path,
) -> None:
    (tmp_path / "app.py").write_text("", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("", encoding="utf-8")
    for ignored in (".venv", "__pycache__", "node_modules"):
        (tmp_path / ignored).mkdir()
        (tmp_path / ignored / "skipped.py").write_text("", encoding="utf-8")
    assert [Path(entry[0]).name for entry in source_signature(tmp_path)] == ["app.py"]


def raw_get(base: str, path: str, host_header: str | None) -> tuple[int, str]:
    address = base.removeprefix("http://")
    connection = http.client.HTTPConnection(address, timeout=30)
    try:
        connection.putrequest("GET", path, skip_host=True)
        if host_header is not None:
            connection.putheader("Host", host_header)
        connection.endheaders()
        response = connection.getresponse()
        return response.status, response.read().decode()
    finally:
        connection.close()


@pytest.mark.parametrize("path", ["/index.html", "/manifest.json", "/"])
@pytest.mark.parametrize(
    "host_header",
    ["evil.example", "evil.example:80", "127.0.0.1", "localhost:1", None, "127.0.0.1.evil.example"],
    ids=["foreign", "foreign_port", "no_port", "wrong_port", "missing", "suffix"],
)
def test_a_foreign_host_header_is_refused_before_anything_is_served(
    served: tuple[str, Path], path: str, host_header: str | None
) -> None:
    base, _ = served
    status, body = raw_get(base, path, host_header)
    assert status == HTTPStatus.FORBIDDEN
    assert body.startswith("motif/viewer/server.py: host: ")


@pytest.mark.parametrize("name", ["127.0.0.1", "localhost", "LOCALHOST", "[::1]"])
def test_the_loopback_names_with_the_served_port_are_accepted(
    served: tuple[str, Path], name: str
) -> None:
    base, _ = served
    port = base.rsplit(":", 1)[1]
    status, _ = raw_get(base, "/index.html", f"{name}:{port}")
    assert status == HTTPStatus.OK


def test_an_explicitly_allowed_host_is_accepted(tmp_path: Path) -> None:
    write_app(tmp_path, "first")
    server = make_server(
        ManifestSource(["served_app:rag"], tmp_path, None),
        "127.0.0.1",
        0,
        allowed_hosts=("viewer.internal",),
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{server.server_port}"
        assert raw_get(base, "/index.html", f"viewer.internal:{server.server_port}")[0] == 200
        assert raw_get(base, "/index.html", "other.internal")[0] == 403
    finally:
        server.shutdown()
        server.server_close()
