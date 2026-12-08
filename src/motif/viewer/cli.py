import argparse
import json
import shlex
import shutil
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from motif.viewer.diff import diff_manifests
from motif.viewer.loader import ReferenceLoadError, load_reference
from motif.viewer.manifest import build_manifest, is_framework_agent
from motif.viewer.mermaid import mermaid_of
from motif.viewer.page import viewer_html
from motif.viewer.schema import ManifestError, validate_manifest
from motif.viewer.server import (
    LOOPBACK_NAMES,
    ManifestSource,
    make_server,
    manifest_command,
    viewer_url,
)

VIEWER_PAGE = "index.html"


class UsageError(Exception): ...


class ServeError(Exception): ...


def load_agents(reference: str) -> list[Callable[..., Any]]:
    try:
        value = load_reference(
            reference,
            expected="'module:attribute' naming an agent function, a framework agent or a list",
        )
    except ReferenceLoadError as error:
        raise UsageError(f"motif/viewer/cli.py: {reference}: {error.reason}") from error
    agents = list(value) if isinstance(value, list | tuple) else [value]
    if not agents or not all(callable(agent) or is_framework_agent(agent) for agent in agents):
        raise UsageError(
            f"motif/viewer/cli.py: {reference}: is not a callable, a framework agent or a list "
            "of them"
        )
    return agents


def _manifest(arguments: argparse.Namespace) -> int:
    agents = [agent for reference in arguments.agents for agent in load_agents(reference)]
    manifest = build_manifest(
        agents, version=arguments.version, all_functions=arguments.all_functions
    )
    if arguments.format == "mermaid":
        text = mermaid_of(manifest)
    else:
        text = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    _write(text, arguments.output)
    return 0


def _write(text: str, output: str | None) -> None:
    if output is None:
        sys.stdout.write(text)
    else:
        Path(output).write_text(text, encoding="utf-8")


def read_manifest(source: str) -> dict[str, Any]:
    path = Path(source)
    if not path.is_file():
        raise UsageError(f"motif/viewer/cli.py: diff: {source}: file not found")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError) as error:
        raise ManifestError(f"motif/viewer/cli.py: diff: {source}: not JSON: {error}") from error
    try:
        validate_manifest(manifest)
    except ManifestError as error:
        raise ManifestError(f"motif/viewer/cli.py: diff: {source}: {error}") from error
    result: dict[str, Any] = manifest
    return result


def _diff(arguments: argparse.Namespace) -> int:
    difference = diff_manifests(read_manifest(arguments.old), read_manifest(arguments.new))
    if arguments.format == "markdown":
        text = difference.markdown()
    elif arguments.format == "json":
        text = json.dumps(difference.record(), ensure_ascii=False, indent=2) + "\n"
    else:
        text = difference.text()
    _write(text, arguments.output)
    return 1 if arguments.exit_code and difference.changed else 0


def _dev(arguments: argparse.Namespace) -> int:
    for reference in arguments.agents:
        load_agents(reference)
    command = manifest_command(
        arguments.agents, arguments.version, all_functions=arguments.all_functions
    )
    source = ManifestSource(command, Path.cwd())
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
    print(f"Agent graph: http://{arguments.host}:{server.server_port}{viewer_url()}")
    print("The graph redraws when you save a file. Press Ctrl+C to stop.")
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


def _check_page_input(source: str) -> None:
    path = Path(source)
    if not path.is_file():
        raise UsageError(f"motif/viewer/cli.py: page: {source}: file not found")
    if path.name == VIEWER_PAGE:
        raise UsageError(
            f"motif/viewer/cli.py: page: {source}: file name {path.name} is already taken"
        )


def _copy_beside(source: str, directory: Path) -> str:
    path = Path(source)
    destination = _plain_destination(directory / path.name)
    if not (destination.exists() and destination.resolve() == path.resolve()):
        shutil.copyfile(path, destination)
    return path.name


def _page(arguments: argparse.Namespace) -> int:
    directory = Path(arguments.output)
    manifest = arguments.manifest
    if manifest is not None:
        _check_page_input(manifest)
    directory.mkdir(parents=True, exist_ok=True)
    _plain_destination(directory / VIEWER_PAGE).write_text(viewer_html(), encoding="utf-8")
    url = VIEWER_PAGE
    if manifest is not None:
        url = f"{VIEWER_PAGE}?{urlencode({'manifest': _copy_beside(manifest, directory)})}"
    print(f"Wrote the viewer to {directory}.")
    print(f"Page: {url}")
    served = shlex.quote(str(directory))
    print(f"Local server: python -m http.server --bind 127.0.0.1 --directory {served} 8000")
    print(f"Browser: http://localhost:8000/{url}")
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="motif-viewer")
    commands = parser.add_subparsers(dest="command", required=True)
    manifest = commands.add_parser("manifest", help="write the manifest JSON")
    manifest.add_argument("agents", nargs="+", metavar="module:attribute")
    manifest.add_argument("-o", "--output")
    manifest.add_argument("--version")
    manifest.add_argument("--format", choices=("json", "mermaid"), default="json")
    manifest.add_argument(
        "--all-functions",
        action="store_true",
        help="draw unmarked project functions as nodes too",
    )
    manifest.set_defaults(handler=_manifest)
    dev = commands.add_parser("dev", help="serve the graph and redraw it on every save")
    dev.add_argument("agents", nargs="+", metavar="module:attribute")
    dev.add_argument("--host", default="127.0.0.1")
    dev.add_argument("--port", type=int, default=8000)
    dev.add_argument("--allow-host", action="append", default=[], metavar="HOST")
    dev.add_argument("--version")
    dev.add_argument(
        "--all-functions",
        action="store_true",
        help="draw unmarked project functions as nodes too",
    )
    dev.set_defaults(handler=_dev)
    page = commands.add_parser("page", help="write a viewer page for a manifest into a directory")
    page.add_argument("-o", "--output", required=True, help="output directory")
    page.add_argument("--manifest", help="manifest JSON file")
    page.set_defaults(handler=_page)
    diff = commands.add_parser("diff", help="compare two manifests")
    diff.add_argument("old", help="manifest JSON before the change")
    diff.add_argument("new", help="manifest JSON after the change")
    diff.add_argument("--format", choices=("text", "markdown", "json"), default="text")
    diff.add_argument("-o", "--output")
    diff.add_argument(
        "--exit-code", action="store_true", help="exit with 1 when the structure changed"
    )
    diff.set_defaults(handler=_diff)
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
