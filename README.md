# motif-viewer

English | [한국어](https://github.com/motif-agent/motif-viewer/blob/main/README.ko.md)

A viewer that shows an agent's structure graph in the browser once you add decorators to plain Python functions. It uses the standard library only (`dependencies = []`) and never imports the core package `motif.agent` (motif-agent). Dependencies point one way only: `motif.agent → motif.viewer`. The import name is `motif.viewer` and the command is `motif-viewer`. Python 3.12 or later is required.

## Installation

```
pip install motif-viewer
```

You can also run it with `python -m motif.viewer`. The viewer page (`index.html`) ships inside the distribution, so there is nothing else to download.

## Namespace

`motif` is a namespace package (PEP 420) shared by several distributions. This distribution contains only `motif/viewer` and has no `motif/__init__.py`, so it can be installed alongside `motif-agent` (`motif.agent`) and both import under the same `motif`.

## Marking decorators

```python
from motif.viewer import agent, model, step, tool


@tool
def search(query: str) -> list[str]: ...


@model(name="claude-sonnet")
def llm(prompt: str) -> str: ...


@step
def draft(question: str) -> str:
    return llm(f"{question} {search(question)}")


@agent(description="Answers a question")
def rag(question: str) -> str:
    return draft(question)
```

- `agent`, `step`, `tool` and `model` only attach a `NodeMark` (kind, `name`, `description`) to the function and return the same function. Calling conventions and results do not change. Use them bare (`@step`) or with arguments (`@step(name=..., description=...)`).
- A node id is `module.qualified_name`; the name defaults to the function name when `name` is not given.
- `mark_of(function)` returns the attached `NodeMark`, or `None`.

## CLI

```
motif-viewer manifest my_agent:rag [module:attribute ...] [-o manifest.json] [--version V]
motif-viewer dev my_agent:rag [--host 127.0.0.1] [--port 8000] [--allow-host HOST ...] [--version V]
motif-viewer page -o viewer_dir [--manifest manifest.json] [--audit audit.jsonl]
```

- `module:attribute` points to one agent function or a list or tuple of them. Modules are also looked up in the current working directory (`motif.viewer.loader.load_reference`). Exit codes: 0 on success, 2 on usage errors, 1 on failure.
- `manifest` writes the manifest JSON to standard output or to the `-o` file.
- `dev` starts a local server and prints the address `http://<host>:<port>/index.html?manifest=manifest.json&watch=1`. Everything other than `/index.html` (the viewer) and `/manifest.json` returns 404. On each `/manifest.json` request it checks the modification time and size of the `.py` files in the current working directory and, if anything changed, rebuilds the manifest in a separate process. To prevent DNS rebinding, requests with a `Host` header that is not allowed are rejected with 403, and a warning is printed to stderr when `--host` is not a loopback address.
- `page` builds a static page for viewing an existing manifest JSON and an audit log JSONL (for example, the output of the core package's manifest command and `JsonlAuditSink`). It writes `index.html` into the directory, copies the input files next to it, and prints the address to open along with a `python -m http.server --bind 127.0.0.1` command. If an input file is missing, names collide, or the output location is a symbolic link, it writes nothing and reports a usage error (2).

## Manifest contract

`build_manifest(agents, *, version=None, root=None, generated_at=None)` produces a schema v1 JSON (dict). The constants and validation are owned by `motif.viewer.schema`, which is the single definition of the shape this viewer reads.

- Top-level keys: `schema_version` (`"1"`), `generated_at`, `version`, `agents`, `nodes`, `slots`, `edges`, `diagnostics`. Manifests produced by this package have an empty `slots` list. The viewer reads `policy` and `catalog` when present and works without them.
- Node fields (`NODE_FIELDS`): `id`, `kind`, `name`, `role`, `description`, `grants`, `requires`, `route`, `dimension`, `location`, `interface`, `calls`, `permission`. Defaults for the optional fields this package does not fill (`null` for `role`, `route`, `dimension`, `calls`, `permission`; `[]` for `grants`, `requires`) are defined in one place, `node_record`.
- Edges: `{"from", "to", "certainty"}`. `certainty` is `confirmed`, `possible` or `unresolved`, and only the strongest value is kept between the same two nodes (`strengthen_edge`). Targets that cannot be resolved are linked as `unresolved:<expression>` (`UNRESOLVED_TARGET_PREFIX`).
- Diagnostics: `{"level", "code", "message", "node_id"}`. `level` is `error`, `warning` or `info`, sorted in that order (`LEVEL_RANK`), then by `code`, `node_id` and `message` (`Diagnostic`).
- `validate_manifest(manifest)` checks the top-level keys, list types, node fields, edge certainty and diagnostic levels, and raises `ManifestError` on any mismatch.

### Analysis rules

- Starting from the entry functions, it follows the bodies of `agent` and `step` nodes. `tool` and `model` are leaf nodes. An unmarked entry function is treated as an agent; an entry function that is not an agent, or two agents with the same name, raise `ManifestError`.
- Call targets are looked up in closures, module globals and builtins, following dotted paths. `self.method()` and `Planner().plan()` are looked up on the class.
- Unmarked functions are followed into as long as they live under `root` (the current working directory by default) and outside `site-packages` and `dist-packages`. The same function is never followed twice.
- Passing a marked function as an argument (or as an element of a list, tuple or set passed as an argument) creates a `possible` edge.
- Calls at the top level of a body are `confirmed`. Calls inside branches, loops, `try`, conditional expressions, the right side of `and`/`or`, comprehensions or inner functions, or after a preceding `return` or `raise`, are `possible`. Subscript calls, calls through local names and calls to names that cannot be found are `unresolved`.
- Diagnostic codes: `dynamic_dispatch` and `source_unavailable` (warning), `conditional_call` (info).

## Public API

Public names are each module's `__all__` and are pinned by `tests/test_public_surface.py`.

| Module | Public names |
|---|---|
| `motif.viewer` | `agent`, `step`, `tool`, `model`, `mark_of`, `NodeKind`, `NodeMark`, `build_manifest`, `ManifestError`, `viewer_html` |
| `motif.viewer.schema` | `MANIFEST_SCHEMA_VERSION`, `UNRESOLVED_TARGET_PREFIX`, `LEVEL_RANK`, `NODE_FIELDS`, `Diagnostic`, `ManifestError`, `node_record`, `strengthen_edge`, `validate_manifest` |
| `motif.viewer.analysis` | `Certainty`, `FunctionNode`, `conditional_calls`, `definition_of`, `display_path`, `dotted_path`, `find_function`, `interface_of`, `is_local`, `resolve` |
| `motif.viewer.loader` | `load_reference`, `ReferenceLoadError` |

`viewer_html()` returns the viewer page HTML as a string. Other tools that want to view manifests of the same schema in this viewer only need to follow the contract in `motif.viewer.schema`.

## Audit records read by the viewer

The viewer page also reads JSON Lines audit records. Each line must have string fields `schema_version`, `event_id`, `timestamp`, `event_type` and `run_id`, and `event_type` must be in the list of known events defined in the page (15 kinds, such as `run.started`). Events outside the list and malformed lines are skipped and counted.

## Tests

```
uv sync
make quality
```

`make quality` runs ruff lint and format checks, mypy strict, and pytest with at least 90% coverage. The tests never import `motif.agent`, and a subprocess checks that the `manifest` command works from source alone without `site-packages` (`tests/test_isolation.py`). `tests/test_dependencies.py` pins that the package imports only the standard library and itself, that dependencies are empty, and that the shared namespace `src/motif` has no `__init__.py`.

## Release

- `.github/workflows/ci.yml` runs `make quality` on Python 3.12 and 3.13 for every PR and push to `main`.
- `.github/workflows/publish.yml` runs `make quality` and `uv build` when a `v*` tag is pushed, then uploads to TestPyPI and PyPI in that order. It uses Trusted Publishing without tokens, so this repository, `publish.yml` and the environment names (`testpypi`, `pypi`) must first be registered as trusted publishers on PyPI and TestPyPI.
- The sdist contains only `src/motif`, `tests`, `README.md`, `README.ko.md`, `LICENSE` and `pyproject.toml`; the wheel contains only `motif/viewer`.
