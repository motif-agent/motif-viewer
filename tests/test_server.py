import http.client
import json
import os
import sys
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from http import HTTPStatus
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from tystio.viewer import viewer_html
from tystio.viewer.server import (
    RUN_TOKEN_HEADER,
    VIEWER_URL,
    ManifestSource,
    RunCommand,
    make_server,
    manifest_command,
    source_signature,
    viewer_url,
)

APP = """
from tystio.viewer import agent, step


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
        ManifestSource(manifest_command(["served_app:rag"]), tmp_path), "127.0.0.1", 0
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


def test_the_page_refuses_to_be_framed(served: tuple[str, Path]) -> None:
    base, _ = served
    with urllib.request.urlopen(f"{base}/index.html", timeout=30) as response:
        assert response.headers["Content-Security-Policy"] == "frame-ancestors 'none'"
        assert response.headers["X-Frame-Options"] == "DENY"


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
    assert body.startswith("tystio/viewer/server.py: host: ")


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
        ManifestSource(manifest_command(["served_app:rag"]), tmp_path),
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


def test_a_manifest_command_that_cannot_start_is_reported(tmp_path: Path) -> None:
    source = ManifestSource([str(tmp_path / "missing-command")], tmp_path)
    status, body = source.current()
    assert status == HTTPStatus.INTERNAL_SERVER_ERROR
    assert body.decode().startswith("tystio/viewer/server.py: manifest: ")


def test_the_manifest_command_carries_the_version() -> None:
    command = manifest_command(["app:rag"], "2026.11")
    assert command[1:] == ["-m", "tystio.viewer", "manifest", "app:rag", "--version", "2026.11"]
    assert manifest_command(["app:rag"])[-1] == "app:rag"


def test_the_manifest_command_carries_the_all_functions_flag() -> None:
    assert manifest_command(["app:rag"], all_functions=True)[-2:] == ["app:rag", "--all-functions"]


RUNNER = """
import json
import sys
import time

request = json.load(sys.stdin)
mode = request["input"].get("mode", "ok")
response = {
    "run_id": "run-1",
    "status": "ok",
    "outcome": "release",
    "reason": None,
    "output": request,
    "diagnostics": [],
    "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
    "message": None,
}
if mode == "ok":
    print(json.dumps(response))
elif mode == "refused":
    response.update(status="error", run_id=None, outcome=None, message="unknown agent")
    print(json.dumps(response))
    sys.exit(1)
elif mode == "garbage":
    print("not json")
    sys.stderr.write("the agent exploded")
    sys.exit(3)
elif mode == "huge":
    sys.stdout.write("x" * ((4 << 20) + 1))
elif mode == "sleep":
    time.sleep(5)
"""


@pytest.fixture
def running(tmp_path: Path) -> Iterator[tuple[str, RunCommand]]:
    write_app(tmp_path, "first")
    script = tmp_path / "runner.py"
    script.write_text(RUNNER, encoding="utf-8")
    runner = RunCommand([sys.executable, str(script)], tmp_path, timeout=2)
    server = make_server(
        ManifestSource(manifest_command(["served_app:rag"]), tmp_path),
        "127.0.0.1",
        0,
        runner=runner,
    )
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}", runner
    server.shutdown()
    server.server_close()


def post(
    base: str,
    path: str,
    body: bytes,
    headers: dict[str, str],
) -> tuple[int, str, str]:
    connection = http.client.HTTPConnection(base.removeprefix("http://"), timeout=30)
    try:
        connection.request("POST", path, body=body, headers=headers)
        response = connection.getresponse()
        return response.status, response.getheader("Content-Type", ""), response.read().decode()
    finally:
        connection.close()


def run_headers(base: str, runner: RunCommand, **changes: str | None) -> dict[str, str]:
    headers: dict[str, str | None] = {
        "Origin": base,
        RUN_TOKEN_HEADER: runner.token,
        "Content-Type": "application/json",
    }
    headers.update(changes)
    return {name: value for name, value in headers.items() if value is not None}


def request_body(mode: str = "ok", agent: str = "rag") -> bytes:
    return json.dumps({"agent": agent, "input": {"mode": mode}}).encode()


def test_the_run_url_carries_the_run_path_and_token(
    running: tuple[str, RunCommand],
) -> None:
    _, runner = running
    assert viewer_url() == VIEWER_URL
    assert viewer_url(runner) == f"{VIEWER_URL}&run=run&token={runner.token}"


def test_the_root_of_a_running_server_never_hands_out_the_token(
    running: tuple[str, RunCommand],
) -> None:
    base, runner = running
    status, location, body = fetch(f"{base}/")
    assert (status, location, body) == (HTTPStatus.FOUND, VIEWER_URL, "")
    assert runner.token not in location


def test_a_run_passes_the_request_to_the_command_and_returns_its_response(
    running: tuple[str, RunCommand],
) -> None:
    base, runner = running
    status, content_type, body = post(base, "/run", request_body(), run_headers(base, runner))
    assert status == HTTPStatus.OK
    assert content_type.startswith("application/json")
    response = json.loads(body)
    assert response["status"] == "ok" and response["outcome"] == "release"
    assert response["output"] == {"agent": "rag", "input": {"mode": "ok"}}


def test_an_error_response_is_relayed_even_when_the_command_exits_non_zero(
    running: tuple[str, RunCommand],
) -> None:
    base, runner = running
    status, _, body = post(base, "/run", request_body("refused"), run_headers(base, runner))
    assert status == HTTPStatus.OK
    assert json.loads(body)["message"] == "unknown agent"


@pytest.mark.parametrize(
    ("mode", "expected", "detail"),
    [
        ("garbage", HTTPStatus.BAD_GATEWAY, "exit code 3, no valid response: the agent exploded"),
        ("huge", HTTPStatus.BAD_GATEWAY, "response exceeds"),
        ("sleep", HTTPStatus.GATEWAY_TIMEOUT, "timed out after 2s"),
    ],
)
def test_a_command_that_does_not_answer_properly_is_reported(
    running: tuple[str, RunCommand], mode: str, expected: HTTPStatus, detail: str
) -> None:
    base, runner = running
    status, content_type, body = post(base, "/run", request_body(mode), run_headers(base, runner))
    assert status == expected
    assert content_type.startswith("text/plain")
    assert body.startswith("tystio/viewer/server.py: run: ") and detail in body


def test_an_invalid_response_shape_is_reported(tmp_path: Path) -> None:
    script = tmp_path / "shape.py"
    script.write_text('print(\'{"status": "done"}\')', encoding="utf-8")
    status, body = RunCommand([sys.executable, str(script)], tmp_path).run(
        {"agent": "rag", "input": {}}
    )
    assert status == HTTPStatus.BAD_GATEWAY
    assert b"run response: missing field run_id" in body


def test_a_command_that_cannot_start_is_reported(tmp_path: Path) -> None:
    status, body = RunCommand([str(tmp_path / "missing")], tmp_path).run(
        {"agent": "rag", "input": {}}
    )
    assert status == HTTPStatus.BAD_GATEWAY
    assert body.decode().startswith("tystio/viewer/server.py: run: ")


def test_only_one_run_happens_at_a_time(running: tuple[str, RunCommand]) -> None:
    base, runner = running
    results: list[int] = []
    first = threading.Thread(
        target=lambda: results.append(
            post(base, "/run", request_body("sleep"), run_headers(base, runner))[0]
        )
    )
    first.start()
    deadline = threading.Event()
    while not runner.busy and not deadline.wait(0.01):
        pass
    status, _, body = post(base, "/run", request_body(), run_headers(base, runner))
    first.join()
    assert status == HTTPStatus.CONFLICT
    assert "another run is in progress" in body
    assert results == [HTTPStatus.GATEWAY_TIMEOUT]


@pytest.mark.parametrize(
    ("changes", "expected", "detail"),
    [
        ({"Origin": None}, HTTPStatus.FORBIDDEN, "origin None"),
        ({"Origin": "http://evil.example"}, HTTPStatus.FORBIDDEN, "is not this viewer"),
        ({RUN_TOKEN_HEADER: "guess"}, HTTPStatus.FORBIDDEN, "does not match"),
        ({RUN_TOKEN_HEADER: None}, HTTPStatus.FORBIDDEN, "does not match"),
        ({"Content-Type": "text/plain"}, HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "application/json"),
    ],
    ids=["no_origin", "foreign_origin", "wrong_token", "no_token", "form_content"],
)
def test_a_run_request_from_outside_the_viewer_is_refused(
    running: tuple[str, RunCommand],
    changes: dict[str, str | None],
    expected: HTTPStatus,
    detail: str,
) -> None:
    base, runner = running
    status, _, body = post(base, "/run", request_body(), run_headers(base, runner, **changes))
    assert status == expected
    assert body.startswith("tystio/viewer/server.py: run: ") and detail in body


def test_a_run_request_needs_a_bounded_length(running: tuple[str, RunCommand]) -> None:
    base, runner = running
    connection = http.client.HTTPConnection(base.removeprefix("http://"), timeout=30)
    try:
        connection.putrequest("POST", "/run")
        for name, value in run_headers(base, runner).items():
            connection.putheader(name, value)
        connection.endheaders()
        assert connection.getresponse().status == HTTPStatus.LENGTH_REQUIRED
    finally:
        connection.close()
    headers = run_headers(base, runner, **{"Content-Length": str((1 << 20) + 1)})
    connection = http.client.HTTPConnection(base.removeprefix("http://"), timeout=30)
    try:
        connection.putrequest("POST", "/run")
        for name, value in headers.items():
            connection.putheader(name, value)
        connection.endheaders()
        assert connection.getresponse().status == HTTPStatus.REQUEST_ENTITY_TOO_LARGE
    finally:
        connection.close()


@pytest.mark.parametrize(
    ("body", "detail"),
    [
        (b"{not json", "body is not JSON"),
        (b'{"agent": "", "input": []}', "agent must be a non-empty text; input must be"),
    ],
)
def test_a_malformed_run_request_is_rejected(
    running: tuple[str, RunCommand], body: bytes, detail: str
) -> None:
    base, runner = running
    status, _, text = post(base, "/run", body, run_headers(base, runner))
    assert status == HTTPStatus.BAD_REQUEST
    assert detail in text


def test_post_is_served_only_on_the_run_path_of_a_running_server(
    served: tuple[str, Path], running: tuple[str, RunCommand]
) -> None:
    plain, _ = served
    base, runner = running
    assert post(plain, "/run", request_body(), {"Origin": plain})[0] == HTTPStatus.NOT_FOUND
    assert post(base, "/other", request_body(), run_headers(base, runner))[0] == 404
    foreign = run_headers(base, runner, Host="evil.example")
    assert post(base, "/run", request_body(), foreign)[0] == HTTPStatus.FORBIDDEN


def test_a_run_timeout_must_be_positive(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="tystio/viewer/server.py: run: timeout: must be positive"):
        RunCommand(["true"], tmp_path, timeout=0)
