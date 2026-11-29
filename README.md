<p align="right"><b>English</b> · <a href="README.ko.md">한국어</a></p>

<div align="center">

<img src=".github/assets/banner.svg" alt="motif viewer: See the shape of your agent. Decorate plain Python functions and get a live call graph in your browser." width="100%">

<br>
<br>

<p>
A zero-dependency viewer that turns plain Python agent code into a browsable call graph.<br>
Mark functions with <code>@agent</code>, <code>@step</code>, <code>@tool</code> and <code>@model</code>. Nothing else changes.
</p>

<p>
<a href="https://github.com/motif-agent/motif-viewer/actions/workflows/ci.yml"><img src="https://github.com/motif-agent/motif-viewer/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
<a href="https://pypi.org/project/motif-viewer/"><img src="https://img.shields.io/pypi/v/motif-viewer?style=flat-square&label=pypi&labelColor=0A0C10&color=3DDC97" alt="PyPI version"></a>
<a href="https://pypi.org/project/motif-viewer/"><img src="https://img.shields.io/pypi/pyversions/motif-viewer?style=flat-square&label=python&labelColor=0A0C10&color=3DDC97" alt="Python versions"></a>
<a href="#zero-dependencies"><img src="https://img.shields.io/badge/dependencies-0-3DDC97?style=flat-square&labelColor=0A0C10" alt="Zero dependencies"></a>
<a href="https://pypi.org/project/motif-viewer/"><img src="https://img.shields.io/badge/platform-OS%20independent-3DDC97?style=flat-square&labelColor=0A0C10" alt="Platform: OS independent"></a>
<a href="LICENSE"><img src="https://img.shields.io/pypi/l/motif-viewer?style=flat-square&label=license&labelColor=0A0C10&color=3DDC97" alt="License"></a>
</p>

<p>
<a href="#quick-start"><b>Quick Start</b></a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="#preview"><b>Demo</b></a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="#usage"><b>Usage</b></a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="https://motif-agent.github.io/motif-doc"><b>Documentation</b></a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="#reference"><b>Reference</b></a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="https://github.com/motif-agent/motif-agent"><b>motif-agent</b></a>
</p>

</div>

<br>

## Preview

<div align="center">
<img src=".github/assets/demo.gif" alt="The motif viewer page: a support agent's call graph after loading its manifest, the detail panel for one step, and the same graph with an audit log overlaid showing completed, failed and blocked nodes." width="100%">
<br>
<sub>The bundled viewer on a small support agent: the declared structure first, then a run from an audit log laid over it. The viewer UI is in Korean.</sub>
</div>

<br>

## Why motif viewer

Agent code grows sideways. A single entry point fans out into helpers, a model call hides behind a router, a tool is picked from a dict at runtime. Reading the source no longer tells you the shape, and a diagram drawn by hand goes stale with the next commit.

motif viewer draws that shape from the code itself:

- **It does not ask you to change how you write agents.** The decorators attach a small mark and return the very same function. Calls, signatures and return values are untouched.
- **It does not run your agent.** Your module is imported so the functions exist, but none of them is called. The graph comes from reading the source with `ast`, so no API keys, network or test inputs are needed.
- **It tells you what it is not sure about.** Every edge is `confirmed`, `possible` or `unresolved`, and anything it cannot resolve statically becomes a diagnostic instead of a silent gap.
- **It is one package with nothing underneath.** The standard library is the only dependency, and the viewer is a single HTML file shipped inside the wheel.

<br>

## Features

<table>
<tr>
<td width="50%" valign="top">

**Marks, not a framework**<br>
<sub>`@agent`, `@step`, `@tool` and `@model` work bare or with `name=` and `description=`. Remove them and your code behaves exactly the same.</sub>

</td>
<td width="50%" valign="top">

**Static and side-effect free**<br>
<sub>Call sites are resolved through closures, module globals, builtins, dotted paths, `self.method()` and `Planner().plan()`. Nothing in your agent is executed.</sub>

</td>
</tr>
<tr>
<td valign="top">

**Edges that admit uncertainty**<br>
<sub>Top-level calls are `confirmed`. Calls inside branches, loops, `try`, comprehensions or after an early `return` are `possible`. Dynamic dispatch is `unresolved` and reported.</sub>

</td>
<td valign="top">

**Live reload while you code**<br>
<sub>`motif-viewer dev` serves the graph locally and rebuilds it in a separate process whenever a `.py` file in the working directory changes.</sub>

</td>
</tr>
<tr>
<td valign="top">

**Run overlay from an audit log**<br>
<sub>Load a JSON Lines audit log, for example from motif-agent's `JsonlAuditSink`, and each node shows whether it completed, failed, was blocked or never ran.</sub>

</td>
<td valign="top">

**Share as static files**<br>
<sub>`motif-viewer page` writes the viewer, the manifest and an optional audit log into one folder that any static file server can host.</sub>

</td>
</tr>
<tr>
<td valign="top">

<a id="zero-dependencies"></a>**Zero dependencies**<br>
<sub>`dependencies = []`, enforced by tests. The viewer page runs under a strict Content Security Policy with no external requests.</sub>

</td>
<td valign="top">

**An open manifest contract**<br>
<sub>The graph is a versioned JSON document (`schema_version: "1"`) with a validator. Any tool that emits it can use this viewer.</sub>

</td>
</tr>
</table>

<br>

## Quick Start

Requires Python 3.12 or later.

```bash
pip install motif-viewer
```

Save this as `my_agent.py`:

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

Start the viewer from the same directory:

```bash
motif-viewer dev my_agent:rag
```

```text
에이전트 그래프: http://127.0.0.1:8000/index.html?manifest=manifest.json&watch=1
파일을 저장하면 그래프가 다시 그려집니다. 끝내려면 Ctrl+C를 누르세요.
```

Open the printed URL. Edit `my_agent.py`, save, and the graph redraws. The CLI messages are currently in Korean: the first line is the graph URL, the second says the graph redraws on save and Ctrl+C stops the server.

> [!TIP]
> Prefer not to install anything? `uvx motif-viewer dev my_agent:rag` runs the same command in a throwaway environment.

<br>

## Usage

### Export a manifest

Write the graph as JSON for CI, code review or another tool.

```bash
motif-viewer manifest my_agent:rag -o manifest.json
```

Each decorated function becomes a node, and each call becomes an edge with a certainty:

```json
{
  "id": "my_agent.rag",
  "kind": "agent",
  "name": "rag",
  "description": "Answers a question",
  "location": { "file": "my_agent.py", "line": 17 },
  "interface": { "text": "(question: str) -> str", "...": "..." }
}
```

```json
{ "from": "my_agent.rag", "to": "my_agent.draft", "certainty": "confirmed" }
```

Pass several references, or a list or tuple of agents, to put them in one manifest: `motif-viewer manifest app:agents other:helper`.

### Publish a static viewer

Bundle the viewer with a manifest and, optionally, an audit log.

```bash
motif-viewer page -o viewer --manifest manifest.json --audit audit.jsonl
```

```text
뷰어를 viewer에 썼습니다.
열 주소: index.html?manifest=manifest.json&audit=audit.jsonl
로컬 서버: python -m http.server --bind 127.0.0.1 --directory viewer 8000
브라우저: http://localhost:8000/index.html?manifest=manifest.json&audit=audit.jsonl
```

The output lists the folder, the page address, a ready-to-run local server command, and the browser URL. You can also open the page and drag files onto it.

### Build a manifest from Python

```python
from motif.viewer import build_manifest
from motif.viewer.schema import validate_manifest

from my_agent import rag

manifest = build_manifest([rag], version="2026.11")
validate_manifest(manifest)
```

`validate_manifest` raises `ManifestError` when the document does not match schema v1, so the same check can guard manifests produced by other tools.

### With motif-agent

[motif-agent](https://github.com/motif-agent/motif-agent) is a runtime that mediates model and tool calls and releases only results that pass policy checks. It depends on motif-viewer, and its audit log (`JsonlAuditSink`) is the JSON Lines format the run overlay reads. Feed both files to `motif-viewer page` to see the declared structure and a real run side by side. The [motif developer docs](https://motif-agent.github.io/motif-doc) cover the runtime, its audit log and how it uses this viewer.

<br>

## Architecture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/assets/architecture-dark.svg">
  <img src=".github/assets/architecture.svg" alt="Architecture: decorated Python functions are read by static analysis (marks.py, analysis.py, manifest.py, schema.py) into a schema v1 manifest.json, which the single-file viewer renders. The CLI opens it three ways: manifest, dev and page." width="100%">
</picture>

| Module | Responsibility |
|---|---|
| `marks.py` | The four decorators and `mark_of`. Marks live in one attribute on the function. |
| `analysis.py` | Resolves call targets and decides whether a call is conditional. |
| `manifest.py` | Walks `agent` and `step` bodies from each entry point and builds nodes, edges and diagnostics. |
| `schema.py` | Owns the schema v1 constants, field defaults and `validate_manifest`. |
| `loader.py` | Imports `module:attribute` references, also from the current directory. |
| `server.py` | The `dev` server: two routes, file-change detection, rebuilds in a subprocess, `Host` checks. |
| `cli.py` | The `manifest`, `dev` and `page` commands. |
| `index.html` | The viewer: graph, details, diagnostics and the run overlay, in one file. |

<br>

## Comparison

How motif viewer relates to other ways of understanding an agent's structure. These are approaches, not specific products, and each has a place.

| | Hand-drawn diagram | Framework graph export | Runtime tracing | **motif viewer** |
|---|:---:|:---:|:---:|:---:|
| Works on plain Python functions | Yes | Only that framework's graphs | Usually, with instrumentation | **Yes** |
| Needs the agent to run | No | Usually no | Yes | **No** |
| Stays in sync with the code | No | Yes | Yes | **Yes** |
| Shows calls that *might* happen | If drawn | Declared edges only | No | **Yes, as `possible`** |
| Shows what *did* happen | No | No | Yes | **With an audit log** |
| Extra dependencies or services | None | The framework | An SDK, often a backend | **None** |

motif viewer is a static map. It complements tracing rather than replacing it: use it to see what your code can do, and a tracer or an audit log to see what a run actually did.

<br>

## Roadmap

**Shipped in 0.1.0**

- [x] `@agent`, `@step`, `@tool`, `@model` decorators and `mark_of`
- [x] Static call-graph analysis with `confirmed` / `possible` / `unresolved` edges and diagnostics
- [x] Manifest schema v1 with `validate_manifest`
- [x] `manifest`, `dev` and `page` commands
- [x] Single-file viewer with node details, diagnostics and an audit-log run overlay
- [x] Releases to PyPI through Trusted Publishing

There is no published plan beyond 0.1.0 yet. Ideas and requests are tracked in [Issues](https://github.com/motif-agent/motif-viewer/issues). Changes to the public names are coordinated with motif-agent, which depends on them.

<br>

## Contributing

Contributions are welcome, from typo fixes to analysis rules. The project uses [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/motif-agent/motif-viewer.git
cd motif-viewer
uv sync
make quality
```

`make quality` runs ruff (lint and format check), mypy in strict mode, and pytest with at least 90% branch coverage. CI runs the same target on Python 3.12 and 3.13 for every pull request.

Before you open a pull request, please keep these project rules in mind:

- **Standard library only.** `[project] dependencies` stays empty, and `tests/test_dependencies.py` enforces it.
- **One-way dependency.** `motif.agent` may import `motif.viewer`, never the reverse, including in tests.
- **Shared namespace.** `motif` is a PEP 420 namespace package, so there is no `src/motif/__init__.py`.
- **Stable public surface.** Public names come from each module's `__all__` and are pinned by `tests/test_public_surface.py`.
- **Names over comments.** Code carries no comments or docstrings. Error messages use the form `motif/viewer/<module>.py: <subject>: <reason>`.

Found a bug or an analysis case that resolves wrongly? [Open an issue](https://github.com/motif-agent/motif-viewer/issues/new) with a minimal snippet and the manifest it produced. That is often all that is needed to turn it into a test.

<br>

## Reference

<details>
<summary><b>CLI</b></summary>

<br>

```text
motif-viewer manifest my_agent:rag [module:attribute ...] [-o manifest.json] [--version V]
motif-viewer dev my_agent:rag [--host 127.0.0.1] [--port 8000] [--allow-host HOST ...] [--version V]
motif-viewer page -o viewer_dir [--manifest manifest.json] [--audit audit.jsonl]
```

`python -m motif.viewer` works as well. The viewer page (`index.html`) ships inside the package, so there is nothing else to download.

- `module:attribute` names one agent function, or a list or tuple of them. Modules are also looked up in the current working directory (`motif.viewer.loader.load_reference`). Exit codes: `0` success, `2` usage error, `1` failure.
- `manifest` writes the manifest JSON to stdout, or to the file given with `-o`.
- `dev` starts a local server and prints `http://<host>:<port>/index.html?manifest=manifest.json&watch=1`. Only `/index.html` (the viewer) and `/manifest.json` are served; everything else is 404. On each request for `/manifest.json` it checks the modification time and size of the `.py` files in the working directory and, if any changed, rebuilds the manifest in a separate process. To prevent DNS rebinding, requests with a `Host` header that is not allowed are rejected with 403, and a warning goes to stderr when `--host` is not a loopback address.
- `page` builds a static page for an existing manifest JSON and an audit log in JSON Lines (for example, the output of motif-agent's manifest command and `JsonlAuditSink`). It writes `index.html` into the directory, copies the input files next to it, and prints the address to open and a `python -m http.server --bind 127.0.0.1` command. A missing input file, a file name collision, or an output path that is a symbolic link is a usage error (`2`) and nothing is written.

</details>

<details>
<summary><b>Decorators</b></summary>

<br>

- `agent`, `step`, `tool` and `model` attach a `NodeMark` (kind, `name`, `description`) to the function and return the same function. Use them bare (`@step`) or with arguments (`@step(name=..., description=...)`).
- A node id is `module.qualified_name`. A node's name is `name`, or the function name when `name` is not given.
- `mark_of(function)` returns the attached `NodeMark`, or `None`.

</details>

<details>
<summary><b>Manifest contract (schema v1)</b></summary>

<br>

`build_manifest(agents, *, version=None, root=None, generated_at=None)` returns a schema v1 manifest as a `dict`. The constants and validation live in `motif.viewer.schema`, which is the single definition of the shape this viewer reads.

- **Top-level keys:** `schema_version` (`"1"`), `generated_at`, `version`, `agents`, `nodes`, `slots`, `edges`, `diagnostics`. Manifests built by this package have an empty `slots` list. The viewer reads `policy` and `catalog` when present and works without them.
- **Node fields** (`NODE_FIELDS`): `id`, `kind`, `name`, `role`, `description`, `grants`, `requires`, `route`, `dimension`, `location`, `interface`, `calls`, `permission`. Optional fields this package does not fill default in one place, `node_record`: `role`, `route`, `dimension`, `calls` and `permission` are `null`; `grants` and `requires` are `[]`.
- **Edges:** `{"from", "to", "certainty"}`. `certainty` is `confirmed`, `possible` or `unresolved`, and only the strongest value is kept between the same two nodes (`strengthen_edge`). Targets that cannot be resolved are linked as `unresolved:<expression>` (`UNRESOLVED_TARGET_PREFIX`).
- **Diagnostics:** `{"level", "code", "message", "node_id"}`. `level` is `error`, `warning` or `info`, sorted in that order (`LEVEL_RANK`), then by `code`, `node_id` and `message` (`Diagnostic`).
- `validate_manifest(manifest)` checks the top-level keys, list types, node fields, edge certainty and diagnostic levels, and raises `ManifestError` on any mismatch.

To render manifests from another tool with this viewer, follow the contract in `motif.viewer.schema`.

</details>

<details>
<summary><b>Analysis rules</b></summary>

<br>

- Analysis starts from each entry function and follows the bodies of `agent` and `step` nodes. `tool` and `model` are leaf nodes. An unmarked entry function is treated as an agent. An entry function marked as something other than an agent, or two agents with the same name, raise `ManifestError`.
- Call targets are looked up in closures, module globals and builtins, following dotted paths. `self.method()` and `Planner().plan()` are looked up on the class.
- Unmarked functions are followed into when they live under `root` (the current working directory by default) and outside `site-packages` and `dist-packages`. No function is followed twice.
- Passing a marked function as an argument, or as an element of a list, tuple or set passed as an argument, creates a `possible` edge.
- Calls at the top level of a body are `confirmed`. Calls inside a branch, loop, `try`, conditional expression, the right side of `and` / `or`, a comprehension or a nested function, or after a statement containing `return` or `raise`, are `possible`. Subscript calls, calls to local names and calls to names that cannot be found are `unresolved`.
- Diagnostic codes: `dynamic_dispatch` and `source_unavailable` (warning), `conditional_call` (info).

</details>

<details>
<summary><b>Public API</b></summary>

<br>

Public names are each module's `__all__`, pinned by `tests/test_public_surface.py`.

| Module | Public names |
|---|---|
| `motif.viewer` | `agent`, `step`, `tool`, `model`, `mark_of`, `NodeKind`, `NodeMark`, `build_manifest`, `ManifestError`, `viewer_html` |
| `motif.viewer.schema` | `MANIFEST_SCHEMA_VERSION`, `UNRESOLVED_TARGET_PREFIX`, `LEVEL_RANK`, `NODE_FIELDS`, `Diagnostic`, `ManifestError`, `node_record`, `strengthen_edge`, `validate_manifest` |
| `motif.viewer.analysis` | `Certainty`, `FunctionNode`, `conditional_calls`, `definition_of`, `display_path`, `dotted_path`, `find_function`, `interface_of`, `is_local`, `resolve` |
| `motif.viewer.loader` | `load_reference`, `ReferenceLoadError` |

`viewer_html()` returns the viewer page HTML as a string.

</details>

<details>
<summary><b>Audit log format</b></summary>

<br>

The viewer page also reads audit records in JSON Lines. Each line must have the string fields `schema_version`, `event_id`, `timestamp`, `event_type` and `run_id`, and `event_type` must be one of the known events listed in the page (15 types, such as `run.started`). Lines with unknown events or a malformed shape are skipped and counted.

</details>

<details>
<summary><b>Namespace package</b></summary>

<br>

`motif` is a namespace package (PEP 420) shared by several distributions. This distribution contains only `motif/viewer` and has no `motif/__init__.py`, so it imports cleanly next to `motif-agent` (`motif.agent`) under the same `motif`.

</details>

<details>
<summary><b>Tests and releases</b></summary>

<br>

- Tests never import `motif.agent`. A subprocess test checks that the `manifest` command works from the source tree alone, without `site-packages` (`tests/test_isolation.py`). `tests/test_dependencies.py` pins that the package imports only the standard library and itself, that its dependencies are empty, and that the shared namespace `src/motif` has no `__init__.py`.
- `.github/workflows/ci.yml` runs `make quality` on Python 3.12 and 3.13 for every pull request and every push to `main`.
- `.github/workflows/publish.yml` runs on `v*` tags: `make quality`, `uv build`, then uploads to TestPyPI and PyPI. It uses Trusted Publishing without tokens, so this repository, `publish.yml` and the environment names (`testpypi`, `pypi`) must first be registered as trusted publishers on PyPI and TestPyPI.
- The sdist contains only `src/motif`, `tests`, `README.md`, `LICENSE` and `pyproject.toml`. The wheel contains only `motif/viewer`.

</details>

<br>

## License

[Apache License 2.0](LICENSE)

<br>

<div align="center">

<img src=".github/assets/logo.svg" alt="motif viewer logo" width="56">

<p><b>See the shape of your agent.</b></p>

<p><sub>If motif viewer helped you understand an agent, a star helps other developers find it.</sub></p>

<p>
<a href="https://github.com/motif-agent/motif-viewer"><b>Star on GitHub</b></a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="https://motif-agent.github.io/motif-doc">Docs</a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="https://pypi.org/project/motif-viewer/">PyPI</a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="https://github.com/motif-agent/motif-viewer/issues">Issues</a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="https://github.com/motif-agent/motif-agent">motif-agent</a>
</p>

</div>
