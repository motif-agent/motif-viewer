import argparse
import json
import shlex
import shutil
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from motif.viewer.loader import ReferenceLoadError, load_reference
from motif.viewer.manifest import build_manifest
from motif.viewer.page import viewer_html
from motif.viewer.schema import ManifestError
from motif.viewer.server import LOOPBACK_NAMES, VIEWER_URL, ManifestSource, make_server

VIEWER_PAGE = "index.html"


class UsageError(Exception): ...


class ServeError(Exception): ...


def load_agents(reference: str) -> list[Callable[..., Any]]:
    try:
        value = load_reference(
            reference, expected="'module:attribute' naming an agent function or a list of them"
        )
    except ReferenceLoadError as error:
        raise UsageError(f"motif/viewer/cli.py: {reference}: {error.reason}") from error
    agents = list(value) if isinstance(value, list | tuple) else [value]
    if not agents or not all(callable(agent) for agent in agents):
        raise UsageError(
            f"motif/viewer/cli.py: {reference}: is not a callable or a list of callables"
        )
    return agents


def _manifest(arguments: argparse.Namespace) -> int:
    agents = [agent for reference in arguments.agents for agent in load_agents(reference)]
    manifest = build_manifest(agents, version=arguments.version)
    text = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    if arguments.output is None:
        sys.stdout.write(text)
    else:
        Path(arguments.output).write_text(text, encoding="utf-8")
    return 0


def _dev(arguments: argparse.Namespace) -> int:
    for reference in arguments.agents:
        load_agents(reference)
    source = ManifestSource(arguments.agents, Path.cwd(), arguments.version)
    try:
        server = make_server(source, arguments.host, arguments.port, arguments.allow_host)
    except OSError as error:
        raise ServeError(
            f"motif/viewer/cli.py: dev: {arguments.host}:{arguments.port}: {error.strerror}"
        ) from error
    if arguments.host not in LOOPBACK_NAMES:
        print(
            f"motif/viewer/cli.py: dev: {arguments.host}: is not a loopback address; "
            "anyone who can reach this port can read the agent source graph",
            file=sys.stderr,
        )
    print(f"에이전트 그래프: http://{arguments.host}:{server.server_port}{VIEWER_URL}")
    print("파일을 저장하면 그래프가 다시 그려집니다. 끝내려면 Ctrl+C를 누르세요.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def _plain_destination(destination: Path) -> Path:
    if destination.is_symlink():
        raise UsageError(
            f"motif/viewer/cli.py: page: {destination}: is a symbolic link; refusing to write "
            "through it"
        )
    return destination


def _copy_beside(source: str | None, directory: Path, taken: set[str]) -> str | None:
    if source is None:
        return None
    path = Path(source)
    if path.name in taken:
        raise UsageError(
            f"motif/viewer/cli.py: page: {source}: file name {path.name} is already taken"
        )
    taken.add(path.name)
    destination = _plain_destination(directory / path.name)
    if not (destination.exists() and destination.resolve() == path.resolve()):
        shutil.copyfile(path, destination)
    return path.name


def _page(arguments: argparse.Namespace) -> int:
    directory = Path(arguments.output)
    for source in (arguments.manifest, arguments.audit):
        if source is not None and not Path(source).is_file():
            raise UsageError(f"motif/viewer/cli.py: page: {source}: file not found")
    directory.mkdir(parents=True, exist_ok=True)
    _plain_destination(directory / VIEWER_PAGE).write_text(viewer_html(), encoding="utf-8")
    taken = {VIEWER_PAGE}
    query = {
        name: copied
        for name, copied in (
            ("manifest", _copy_beside(arguments.manifest, directory, taken)),
            ("audit", _copy_beside(arguments.audit, directory, taken)),
        )
        if copied is not None
    }
    url = f"{VIEWER_PAGE}?{urlencode(query)}" if query else VIEWER_PAGE
    print(f"뷰어를 {directory}에 썼습니다.")
    print(f"열 주소: {url}")
    served = shlex.quote(str(directory))
    print(f"로컬 서버: python -m http.server --bind 127.0.0.1 --directory {served} 8000")
    print(f"브라우저: http://localhost:8000/{url}")
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="motif-viewer")
    commands = parser.add_subparsers(dest="command", required=True)
    manifest = commands.add_parser("manifest", help="매니페스트 JSON을 만든다")
    manifest.add_argument("agents", nargs="+", metavar="module:attribute")
    manifest.add_argument("-o", "--output")
    manifest.add_argument("--version")
    manifest.set_defaults(handler=_manifest)
    dev = commands.add_parser("dev", help="그래프를 보여 주고 저장할 때마다 갱신한다")
    dev.add_argument("agents", nargs="+", metavar="module:attribute")
    dev.add_argument("--host", default="127.0.0.1")
    dev.add_argument("--port", type=int, default=8000)
    dev.add_argument("--allow-host", action="append", default=[], metavar="HOST")
    dev.add_argument("--version")
    dev.set_defaults(handler=_dev)
    page = commands.add_parser(
        "page", help="매니페스트·감사 로그를 볼 뷰어 페이지를 디렉터리에 쓴다"
    )
    page.add_argument("-o", "--output", required=True, help="출력 디렉터리")
    page.add_argument("--manifest", help="매니페스트 JSON 파일")
    page.add_argument("--audit", help="감사 로그 JSONL 파일")
    page.set_defaults(handler=_page)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    handler: Callable[[argparse.Namespace], int] = arguments.handler
    try:
        return handler(arguments)
    except UsageError as error:
        print(error, file=sys.stderr)
        return 2
    except (ManifestError, ServeError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
