<p align="right"><b>English</b> · <a href="https://github.com/motif-agent/motif-viewer/blob/main/README.ko.md">한국어</a></p>

<div align="center">

<img src="https://raw.githubusercontent.com/motif-agent/motif-viewer/main/.github/assets/banner.svg" alt="tystio viewer: See the shape of your agent. Decorate plain Python functions and get a live call graph in your browser." width="100%">

<br>
<br>

<p>
A zero-dependency viewer that turns plain Python agent code into a browsable call graph.<br>
Mark functions with <code>@agent</code>, <code>@step</code>, <code>@tool</code> and <code>@model</code>. Nothing else changes.
</p>

<p>
<a href="https://github.com/motif-agent/motif-viewer/actions/workflows/ci.yml"><img src="https://github.com/motif-agent/motif-viewer/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
<a href="https://pypi.org/project/tystio-viewer/"><img src="https://img.shields.io/pypi/v/tystio-viewer?style=flat-square&label=pypi&labelColor=0A0C10&color=3DDC97" alt="PyPI version"></a>
<a href="https://pypi.org/project/tystio-viewer/"><img src="https://img.shields.io/pypi/pyversions/tystio-viewer?style=flat-square&label=python&labelColor=0A0C10&color=3DDC97" alt="Python versions"></a>
<a href="#zero-dependencies"><img src="https://img.shields.io/badge/dependencies-0-3DDC97?style=flat-square&labelColor=0A0C10" alt="Zero dependencies"></a>
<a href="https://pypi.org/project/tystio-viewer/"><img src="https://img.shields.io/badge/platform-OS%20independent-3DDC97?style=flat-square&labelColor=0A0C10" alt="Platform: OS independent"></a>
<a href="https://github.com/motif-agent/motif-viewer/blob/main/LICENSE"><img src="https://img.shields.io/pypi/l/tystio-viewer?style=flat-square&label=license&labelColor=0A0C10&color=3DDC97" alt="License"></a>
</p>

<p>
<a href="#quick-start"><b>Quick Start</b></a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="#preview"><b>Demo</b></a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="#usage"><b>Usage</b></a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="https://motif-agent.github.io/motif-agent"><b>Documentation</b></a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="#reference"><b>Reference</b></a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="https://github.com/motif-agent/motif-agent"><b>tystio-agent</b></a>
</p>

</div>

<br>

## Preview

<div align="center">
<img src="https://raw.githubusercontent.com/motif-agent/motif-viewer/main/.github/assets/demo.gif" alt="The tystio viewer page in dark mode: a small support agent's call graph with a confirmed, a possible and an unresolved edge, then the detail panels of a step, of the unresolved dispatch target and of a tool, with the diagnostics below." width="100%">
<br>
<sub>The bundled viewer on a small support agent.</sub>
</div>

<br>

## Why tystio viewer

Agent code grows sideways. A single entry point fans out into helpers, a model call hides behind a router, a tool is picked from a dict at runtime. Reading the source no longer tells you the shape, and a diagram drawn by hand goes stale with the next commit.

tystio viewer draws that shape from the code itself:

- **It does not ask you to change how you write agents.** The decorators attach a small mark and return the very same function. Calls, signatures and return values are untouched.
- **It does not run your agent.** Your module is imported so the functions exist, but none of them is called. The graph comes from reading the source with `ast`, so no API keys, network or test inputs are needed. A runtime such as tystio-agent can serve the same page with a run endpoint; the run then happens in that runtime, not in the viewer.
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
<sub>Call sites are resolved through closures, module globals, builtins, dotted paths, `self.method()`, `Planner().plan()` and objects whose class the code states, such as `self.client = Client()` or `client: Client`. Calls it cannot trace are listed, not dropped. Nothing in your agent is executed.</sub>

</td>
</tr>
<tr>
<td valign="top">

**Edges that admit uncertainty**<br>
<sub>Top-level calls are `confirmed`. Calls inside branches, loops, `try`, comprehensions or after an early `return` are `possible`. Dynamic dispatch is `unresolved` and reported.</sub>

</td>
<td valign="top">

**Live reload while you code**<br>
<sub>`tystio-viewer dev` serves the graph locally and rebuilds it in a separate process whenever a `.py` file in the working directory changes.</sub>

</td>
</tr>
<tr>
<td valign="top">

**Try an agent from the page**<br>
<sub>When a runtime serves the page with a run endpoint, the agent's detail panel gets a JSON input box and shows each run's outcome, output, diagnostics, `run_id` and `trace_id`. The run itself is recorded by the runtime and its OpenTelemetry bridge, not by the viewer.</sub>

</td>
<td valign="top">

**Share as static files**<br>
<sub>`tystio-viewer page` writes the viewer and a manifest into one folder that any static file server can host.</sub>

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
pip install tystio-viewer
```

Save this as `my_agent.py`:

```python
from tystio.viewer import agent, model, step, tool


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
tystio-viewer dev my_agent:rag
```

```text
Agent graph: http://127.0.0.1:8000/index.html?manifest=manifest.json&watch=1
The graph redraws when you save a file. Press Ctrl+C to stop.
```

Open the printed URL. Edit `my_agent.py`, save, and the graph redraws.

> [!TIP]
> Prefer not to install anything? `uvx tystio-viewer dev my_agent:rag` runs the same command in a throwaway environment.

<br>

## Usage

### Export a manifest

Write the graph as JSON for CI, code review or another tool.

```bash
tystio-viewer manifest my_agent:rag -o manifest.json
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

Pass several references, or a list or tuple of agents, to put them in one manifest: `tystio-viewer manifest app:agents other:helper`.

### See existing code before adding marks

Code without marks still has a shape. Add `--all-functions` and every project function the agent reaches becomes a `function` node, so an agent written with any framework draws a graph before you add a single decorator.

```bash
tystio-viewer dev my_agent:rag --all-functions
```

Marked functions keep their own kind. Functions outside the working directory or inside `site-packages` stay hidden, as without the flag.

Tools you already declared with an agent framework are recognized as `tool` nodes, with or without the flag:

| Framework | Decorator |
|---|---|
| LangChain | `@tool` from `langchain_core` |
| OpenAI Agents SDK | `@function_tool` |
| MCP Python SDK | `@server.tool()` |
| PydanticAI | `@agent.tool`, `@agent.tool_plain` |
| CrewAI | `@tool("name")` |

The decorator is matched by the package and name it resolves to, so an import alias still counts and a home-grown `@tool` does not. A call such as `search.invoke(...)` on the tool object leads to the tool, and the first docstring line becomes its description.

Framework agent objects work too: an OpenAI Agents SDK `Agent`, a CrewAI `Agent` or `Crew`, or a PydanticAI `Agent`. Name one as the entry, or call it from a function, and its tools, handoffs and crew members appear as `possible` edges, because the model decides at run time which of them to use.

```bash
tystio-viewer dev my_agent:triage
```

```python
triage = Agent(name="triage", handoffs=[weather_agent])


async def answer(question: str) -> str:
    return await Runner.run(triage, question)
```

Either `my_agent:triage` or `my_agent:answer` draws `triage`, `weather_agent` and its tools. An agent object must be bound to a name in a project module so that it has an id and a location.

A LangGraph graph, compiled or not, is an agent too. Its nodes become steps named as in the graph, and the graph's own edges connect them: plain edges are `confirmed`, and conditional edges and `Command` destinations are `possible`. The code inside each node is followed as usual, so the tools and models it calls appear under it. A `ToolNode` links to its tools, and a subgraph is drawn as an agent with its own nodes.

```python
builder = StateGraph(State)
builder.add_node("plan", plan)
builder.add_node("tools", ToolNode([search]))
builder.add_edge(START, "plan")
builder.add_conditional_edges("plan", route, {"tools": "tools", END: END})
graph = builder.compile()
```

`tystio-viewer dev my_graph:graph` draws `graph → plan`, `plan → tools` and `tools → search`. A conditional edge whose destinations are given neither by a path map nor by a `Literal` return annotation on its function is drawn as `unresolved` and reported.

If importing your module fails, for example because an API key is read from the environment at import time, the error names the cause (`loading raised KeyError: 'OPENAI_API_KEY'`). A placeholder value is enough, because nothing is called.

### Review structure changes in pull requests

`diff` compares two manifests: which nodes, edges and diagnostics were added, removed or changed, and which tools and models each agent can now reach or no longer reach.

```bash
tystio-viewer diff before.json after.json
```

```text
Summary: nodes +2 -0, edges +2 -0
+ agent my_agent.billing
+ tool my_agent.refund
+ my_agent.billing -> my_agent.refund (confirmed)
+ my_agent.order_status -> my_agent.refund (confirmed)
+ agent support can now reach my_agent.refund
```

`--format markdown` writes a pull request comment with a table and a Mermaid graph that GitHub renders, added nodes in green and removed ones in red. `--exit-code` exits with `1` when the structure changed.

The GitHub Action in this repository does this on every pull request. It builds the manifest on the base commit and on the pull request, writes the report to the job summary, and keeps one comment on the pull request up to date.

```yaml
name: agent structure
on: pull_request
permissions:
  contents: read
  pull-requests: write
jobs:
  structure:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v6
        with:
          python-version: "3.12"
      - run: pip install -r requirements.txt
      - uses: motif-agent/motif-viewer@main
        with:
          agents: my_agent:rag my_agent:triage
```

The step needs a Python that can import your agents, so install your dependencies first; tystio-viewer itself is not installed, because it runs from the action's source with the standard library only. Inputs: `agents` (required, space-separated references), `working-directory`, `all-functions`, `comment` (`"false"` keeps the report in the job summary only), `python` and `github-token`. Output: `changed`. The comment is posted only when the structure changed, and later pushes update it. Pull requests from forks get a read-only token, so there the report stays in the job summary. Pin `@main` to a commit you have reviewed.

### Draw a graph in Markdown

```bash
tystio-viewer manifest my_agent:rag --format mermaid
```

The output is a Mermaid `flowchart`. Put it in a ` ```mermaid ` block and GitHub draws it, so the graph can live in a README or a design document.

### Read a deep graph

The graph flows from the entry agents downward. Every call points down except calls that close a loop, which point back up into the caller, and a function that calls itself shows a loop on its right side. Edges run straight with rounded corners, each in its own lane between two rows, so they cross at right angles instead of lying on top of each other. Unconnected groups sit side by side. Each node starts with an icon on a colored tile that names its kind: a robot for an agent, an arrow for a step, ƒ for a function, a wrench for a tool, a sparkle for a model, a shield for a verifier, swap arrows for a slot, a lock for the release gate and a question mark for an unresolved target. The third line shows the role or, without one, the file and line. Round badges at the bottom right mark an entry point, a node inside a cycle, the number of callers when there are two or more, the number of errors and warnings, the number of unresolved calls, and declared permissions or requirements. The legend explains only the icons and badges the graph uses, and a badge's meaning also appears in the node's tooltip and accessible name. Selecting a node highlights its edges and dims the rest. "Fit" shrinks a wide graph to the panel.

The `−` button, which shows when the pointer or keyboard focus is on a node, folds what it calls, and the folded node shows how many nodes it hides (`+5`). A node that another visible node also calls stays on screen. "Focus here" in a node's details draws that node and what it calls, with the path from its agent above the graph; "Show all" goes back. Choosing a hidden node, for example in the diagnostics, unfolds it. `dev` keeps the view when it redraws.

### Publish a static viewer

Bundle the viewer with a manifest.

```bash
tystio-viewer page -o viewer --manifest manifest.json
```

```text
Wrote the viewer to viewer.
Page: index.html?manifest=manifest.json
Local server: python -m http.server --bind 127.0.0.1 --directory viewer 8000
Browser: http://localhost:8000/index.html?manifest=manifest.json
```

The output lists the folder, the page address, a ready-to-run local server command, and the browser URL. You can also open the page and drag a manifest onto it.

### Build a manifest from Python

```python
from tystio.viewer import build_manifest
from tystio.viewer.schema import validate_manifest

from my_agent import rag

manifest = build_manifest([rag], version="2026.11")
validate_manifest(manifest)
```

`validate_manifest` raises `ManifestError` when the document does not match schema v1, so the same check can guard manifests produced by other tools.

### With tystio-agent

[tystio-agent](https://github.com/motif-agent/motif-agent) is a runtime that mediates model and tool calls and releases only results that pass policy checks. It depends on tystio-viewer and builds its own manifest for this viewer. What a run actually did is not drawn here: tystio-agent records it in its audit log and, through its OpenTelemetry bridge, as spans you open in a tracing backend by `trace_id`. A runtime that wants a run button on the page serves it through `tystio.viewer.server` with a `RunCommand` (see the run endpoint reference below). The [tystio developer docs](https://motif-agent.github.io/motif-agent) cover the runtime, its audit log and how it uses this viewer.

<br>

## Architecture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/assets/architecture-dark.svg">
  <img src="https://raw.githubusercontent.com/motif-agent/motif-viewer/main/.github/assets/architecture.svg" alt="Architecture: decorated Python functions are read by static analysis (marks.py, analysis.py, manifest.py, schema.py) into a schema v1 manifest.json, which the single-file viewer renders. The CLI opens it three ways: manifest, dev and page." width="100%">
</picture>

| Module | Responsibility |
|---|---|
| `marks.py` | The four decorators and `mark_of`. Marks live in one attribute on the function. |
| `analysis.py` | Resolves call targets and decides whether a call is conditional. |
| `manifest.py` | Walks `agent` and `step` bodies from each entry point and builds nodes, edges and diagnostics. |
| `schema.py` | Owns the schema v1 constants, field defaults and `validate_manifest`. |
| `loader.py` | Imports `module:attribute` references, also from the current directory. |
| `server.py` | The local server: the page, the manifest rebuilt in a subprocess on file changes, an optional `/run` endpoint that hands requests to a command, `Host`, `Origin` and token checks, and headers that keep other pages from framing the viewer. |
| `mermaid.py` | Writes a manifest as a Mermaid flowchart. |
| `diff.py` | Compares two manifests and reports the change as text or Markdown. |
| `cli.py` | The `manifest`, `dev`, `page` and `diff` commands. |
| `action.yml`, `action/structure_diff.sh` | The GitHub Action that reports structure changes on pull requests. |
| `index.html` | The viewer: graph with folding and focus, details, diagnostics and, when served with a run endpoint, the run panel, in one file. |

<br>

## Comparison

How tystio viewer relates to other ways of understanding an agent's structure. These are approaches, not specific products, and each has a place.

| | Hand-drawn diagram | Framework graph export | Runtime tracing | **tystio viewer** |
|---|:---:|:---:|:---:|:---:|
| Works on plain Python functions | Yes | Only that framework's graphs | Usually, with instrumentation | **Yes** |
| Needs the agent to run | No | Usually no | Yes | **No** |
| Stays in sync with the code | No | Yes | Yes | **Yes** |
| Shows calls that *might* happen | If drawn | Declared edges only | No | **Yes, as `possible`** |
| Shows what *did* happen | No | No | Yes | **No, use a tracer** |
| Extra dependencies or services | None | The framework | An SDK, often a backend | **None** |

tystio viewer is a static map. It complements tracing rather than replacing it: use it to see what your code can do, and a tracer such as an OpenTelemetry backend to see what a run actually did.

<br>

## Roadmap

**Not released yet**

- [x] `manifest --format mermaid` writes the graph as a Mermaid flowchart
- [x] `diff` compares two manifests as text or Markdown, with `--exit-code`
- [x] A GitHub Action posts the structure change of each pull request as one comment
- [x] Method calls on objects whose class the code states are followed: locals built from a class or annotated with one, and attributes set once in `__init__`
- [x] Calls that cannot be traced are reported (`untracked_call`), and calling the result of a call, such as `getattr(o, name)()` or `TOOLS.get(name)()`, is `unresolved`
- [x] LangGraph graphs can be entries: nodes are steps, graph edges are drawn, and a `ToolNode` links to its tools
- [x] The viewer folds what a node calls with the button on the node, shows only what a node reaches from its details, and shows the path from the agent above the graph
- [x] The viewer lays the graph out in layers with fewer crossings, marks each node's kind with an icon and its state with badges, highlights the edges of the selected node, and can fit a wide graph to the panel

**Changed in 0.3.0**

- [x] The project is renamed from motif-viewer to tystio-viewer: install `tystio-viewer`, import `tystio.viewer`, and run `tystio-viewer`. 0.3.0 is the first release of `tystio-viewer`; the previous release on PyPI is `motif-viewer` 0.2.0, which the new distribution does not replace, so uninstall it with `python -m pip uninstall motif-viewer`. The repository and the Action reference stay `motif-agent/motif-viewer`. The marker attribute is `__tystio_viewer_mark__`, the run token header is `X-Tystio-Run-Token`, and the Action's variables start with `TYSTIO_`. Manifests written by 0.2 still load and diff
- [x] `--all-functions` draws unmarked project functions as `function` nodes, so existing code shows a graph before any decorator is added
- [x] Tools declared with LangChain, OpenAI Agents SDK, MCP, PydanticAI and CrewAI decorators are drawn as `tool` nodes
- [x] OpenAI Agents SDK, CrewAI and PydanticAI agent objects can be entries, with their tools and handoffs
- [x] A module that fails while importing is reported with the exception type and message
- [x] The viewer, CLI output and manifest diagnostics are in English

**Changed in 0.2.0**

- [x] The audit-log run overlay and `page --audit` are removed; runs are inspected in a tracing backend
- [x] Optional `agents[].inputs` in the manifest and a run endpoint contract (`validate_run_request`, `validate_run_response`)
- [x] `motif.viewer.server` is public: `ManifestSource` takes the generating command, `RunCommand` serves `/run`

**Shipped in 0.1.0**

- [x] `@agent`, `@step`, `@tool`, `@model` decorators and `mark_of`
- [x] Static call-graph analysis with `confirmed` / `possible` / `unresolved` edges and diagnostics
- [x] Manifest schema v1 with `validate_manifest`
- [x] `manifest`, `dev` and `page` commands
- [x] Single-file viewer with node details and diagnostics
- [x] Releases to PyPI through Trusted Publishing

There is no published plan beyond 0.3.0 yet. Ideas and requests are tracked in [Issues](https://github.com/motif-agent/motif-viewer/issues). Changes to the public names are coordinated with tystio-agent, which depends on them.

<br>

## Contributing

Contributions are welcome, from typo fixes to analysis rules. The project uses [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/motif-agent/motif-viewer.git
cd motif-viewer
uv sync
make quality
```

`make quality` runs ruff (lint and format check), mypy in strict mode, and pytest with at least 90% branch coverage. CI runs the same target on Python 3.12, 3.13 and 3.14 for every pull request.

Before you open a pull request, please keep these project rules in mind:

- **Standard library only.** `[project] dependencies` stays empty, and `tests/test_dependencies.py` enforces it.
- **One-way dependency.** `tystio.agent` may import `tystio.viewer`, never the reverse, including in tests.
- **Shared namespace.** `tystio` is a PEP 420 namespace package, so there is no `src/tystio/__init__.py`.
- **Stable public surface.** Public names come from each module's `__all__` and are pinned by `tests/test_public_surface.py`.
- **Names over comments.** Code carries no comments or docstrings. Error messages use the form `tystio/viewer/<module>.py: <subject>: <reason>`.

Found a bug or an analysis case that resolves wrongly? [Open an issue](https://github.com/motif-agent/motif-viewer/issues/new) with a minimal snippet and the manifest it produced. That is often all that is needed to turn it into a test.

By taking part you agree to the [Code of Conduct](https://github.com/motif-agent/motif-viewer/blob/main/CODE_OF_CONDUCT.md). Report vulnerabilities privately as described in [SECURITY.md](https://github.com/motif-agent/motif-viewer/blob/main/SECURITY.md), not in an issue.

<br>

## Reference

<details>
<summary><b>CLI</b></summary>

<br>

```text
tystio-viewer manifest my_agent:rag [module:attribute ...] [-o manifest.json] [--format json|mermaid] [--version V] [--all-functions]
tystio-viewer dev my_agent:rag [--host 127.0.0.1] [--port 8000] [--allow-host HOST ...] [--version V] [--all-functions]
tystio-viewer page -o viewer_dir [--manifest manifest.json]
tystio-viewer diff old.json new.json [--format text|markdown] [-o report] [--exit-code]
```

`python -m tystio.viewer` works as well. The viewer page (`index.html`) ships inside the package, so there is nothing else to download. The page is in English.

- `module:attribute` names one agent function or framework agent object, or a list or tuple of them. Modules are also looked up in the current working directory (`tystio.viewer.loader.load_reference`). An exception raised while importing is reported as `loading raised <type>: <message>`. Exit codes: `0` success, `2` usage error, `1` failure.
- `manifest` writes the manifest JSON to stdout, or to the file given with `-o`. With `--format mermaid` it writes a Mermaid flowchart instead.
- `diff` validates both manifests and compares nodes (kind, name, description, interface), edges and their certainty, diagnostics and the tools and models each agent reaches. Line numbers in diagnostic messages are ignored, so moving code does not count as a change. Agents that exist in only one manifest show up as added or removed nodes. `--format markdown` starts with `<!-- tystio-viewer:structure-diff -->` so a bot can find its comment again. A missing file is a usage error (`2`), and a file that is not a valid manifest is a failure (`1`).
- `--all-functions` (on `manifest` and `dev`) draws every unmarked project function the analysis reaches as a `function` node instead of walking through it.
- `dev` starts a local server and prints `http://<host>:<port>/index.html?manifest=manifest.json&watch=1`. Only `/index.html` (the viewer) and `/manifest.json` are served; everything else is 404. `dev` has no run endpoint. On each request for `/manifest.json` it checks the modification time and size of the `.py` files in the working directory and, if any changed, rebuilds the manifest in a separate process. To prevent DNS rebinding, requests with a `Host` header that is not allowed are rejected with 403, and a warning goes to stderr when `--host` is not a loopback address.
- `page` builds a static page for an existing manifest JSON (for example, the output of tystio-agent's manifest command). It writes `index.html` into the directory, copies the manifest next to it, and prints the address to open and a `python -m http.server --bind 127.0.0.1` command. A missing input file, a file name collision, or an output path that is a symbolic link is a usage error (`2`) and nothing is written.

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

`build_manifest(agents, *, version=None, root=None, generated_at=None, all_functions=False)` returns a schema v1 manifest as a `dict`. The constants and validation live in `tystio.viewer.schema`, which is the single definition of the shape this viewer reads.

- **Top-level keys:** `schema_version` (`"1"`), `generated_at`, `version`, `agents`, `nodes`, `slots`, `edges`, `diagnostics`.
- **Agents:** `{"id", "node_id", "entrypoint", "requires"}` and an optional `inputs`, a list of `{"name", "annotation", "default"}` (`AGENT_INPUT_FIELDS`) naming the arguments a run takes. `annotation` and `default` are source text or `null`, and `null` `default` means the input is required. This package does not fill `inputs`; a runtime that knows which parameters are its own (such as a context argument) does. Manifests built by this package have an empty `slots` list. The viewer reads `policy` and `catalog` when present and works without them.
- **Node fields** (`NODE_FIELDS`): `id`, `kind`, `name`, `role`, `description`, `grants`, `requires`, `route`, `dimension`, `location`, `interface`, `calls`, `permission`. Optional fields this package does not fill default in one place, `node_record`: `role`, `route`, `dimension`, `calls` and `permission` are `null`; `grants` and `requires` are `[]`.
- **Edges:** `{"from", "to", "certainty"}`. `certainty` is `confirmed`, `possible` or `unresolved`, and only the strongest value is kept between the same two nodes (`strengthen_edge`). Targets that cannot be resolved are linked as `unresolved:<expression>` (`UNRESOLVED_TARGET_PREFIX`).
- **Diagnostics:** `{"level", "code", "message", "node_id"}`. `level` is `error`, `warning` or `info`, sorted in that order (`LEVEL_RANK`), then by `code`, `node_id` and `message` (`Diagnostic`).
- `validate_manifest(manifest)` checks the top-level keys, list types, agent entries and their `inputs`, node fields, edge certainty and diagnostic levels, and raises `ManifestError` on any mismatch.

To render manifests from another tool with this viewer, follow the contract in `tystio.viewer.schema`.

</details>

<details>
<summary><b>Analysis rules</b></summary>

<br>

- Analysis starts from each entry function and follows the bodies of `agent` and `step` nodes. `tool` and `model` are leaf nodes. An unmarked entry function is treated as an agent. A framework agent object (`FRAMEWORK_AGENT_CLASSES` in `manifest.py`) is an `agent` node named after the variable it is bound to, located at that assignment, and linked by `possible` edges to the members in its `tools`, `handoffs`, `agents` and `toolsets`. A method call on it, such as `crew.kickoff()`, leads to it. For a LangGraph `StateGraph` or `CompiledStateGraph`, each graph node becomes a `step`: a project function keeps its own id and is followed, a marked function keeps its mark, a subgraph is an `agent`, and anything else, such as a `ToolNode` or a library function, is a step named `<graph id>.<node name>` that is not followed. Edges come from `edges` and `waiting_edges` (`confirmed`), and from node `ends` and conditional edge path maps (`possible`); `__start__` is the graph node and `__end__` is left out. An entry function marked as something other than an agent, or two agents with the same name, raise `ManifestError`.
- Call targets are looked up in closures, module globals and builtins, following dotted paths. `self.method()` and `Planner().plan()` are looked up on the class.
- A method call on an object is followed when the code states the object's class: a local or parameter that is assigned only once, from a class call (`client = Client()`) or with a class annotation (`client: Client`); an attribute that `__init__` of the class or a base class assigns only once, from a class call (`self.client = Client()`) or from such a parameter (`self.client = client`).
- Unmarked functions are followed into when they live under `root` (the current working directory by default) and outside `site-packages` and `dist-packages`. No function is followed twice. With `all_functions=True` such a function becomes a `function` node (`NodeKind.FUNCTION`) whose body is followed like a `step`, so the graph shows it and its own edges instead of crediting its calls to the caller.
- A project function decorated with a recognized framework tool decorator (`FRAMEWORK_TOOL_DECORATORS` in `manifest.py`: `langchain_core.tool`, `agents.function_tool`, `mcp` `tool`, `pydantic_ai` `tool` and `tool_plain`, `crewai.tool`) is a `tool` leaf. When the decorator returns an object instead of the function, the object is traced back to its `def` in a project module, and a method call on it leads to the tool.
- Passing a marked function as an argument, or as an element of a list, tuple or set passed as an argument, creates a `possible` edge.
- Calls at the top level of a body are `confirmed`. Calls inside a branch, loop, `try`, conditional expression, the right side of `and` / `or`, a comprehension or a nested function, or after a statement containing `return` or `raise`, are `possible`. Subscript calls, calls on the result of a call (`getattr(o, name)()`, `TOOLS.get(name)()`), calls to local names of unknown class and calls to names that cannot be found are `unresolved`.
- A method call that cannot be traced is not drawn but listed, once per node, in an `untracked_call` diagnostic with its location: a method on a local, parameter or `self` attribute whose class is unknown, or on what a project function returns (`make_client().ask()`). Methods that `str`, `bytes`, `list`, `dict`, `set`, `tuple`, `int` or `float` also have (`append`, `get`, `strip`, ...) and dunder methods are left out, and the list shows the first 8.
- Diagnostic codes: `dynamic_dispatch` and `source_unavailable` (warning), `conditional_call` and `untracked_call` (info). Their messages are in English, whatever language the viewer shows.

</details>

<details>
<summary><b>Public API</b></summary>

<br>

Public names are each module's `__all__`, pinned by `tests/test_public_surface.py`.

| Module | Public names |
|---|---|
| `tystio.viewer` | `agent`, `step`, `tool`, `model`, `mark_of`, `NodeKind`, `NodeMark`, `build_manifest`, `ManifestError`, `viewer_html` |
| `tystio.viewer.schema` | `MANIFEST_SCHEMA_VERSION`, `UNRESOLVED_TARGET_PREFIX`, `LEVEL_RANK`, `NODE_FIELDS`, `AGENT_INPUT_FIELDS`, `RUN_RESPONSE_FIELDS`, `RUN_STATUSES`, `Diagnostic`, `ManifestError`, `RunContractError`, `node_record`, `strengthen_edge`, `validate_manifest`, `validate_run_request`, `validate_run_response` |
| `tystio.viewer.server` | `LOOPBACK_NAMES`, `RUN_TOKEN_HEADER`, `ManifestSource`, `RunCommand`, `make_server`, `manifest_command`, `viewer_url` |
| `tystio.viewer.analysis` | `Certainty`, `FunctionNode`, `conditional_calls`, `definition_of`, `display_path`, `dotted_path`, `find_function`, `first_line_of`, `interface_of`, `is_local`, `resolve` |
| `tystio.viewer.loader` | `load_reference`, `ReferenceLoadError` |

`viewer_html()` returns the viewer page HTML as a string.

</details>

<details>
<summary><b>Run endpoint</b></summary>

<br>

The viewer never runs an agent. A runtime can serve the page with `make_server(source, host, port, allowed_hosts=(), runner=RunCommand(command, root, timeout=300))`; `viewer_url(runner)` is then `index.html?manifest=manifest.json&watch=1&run=run&token=<token>`, and the page shows a run panel on each agent listed in `agents`. The token is only in that address, which the runtime prints to the terminal: `/` always redirects to `viewer_url()` without the token, so a page opened from `/` shows no run panel.

- **Request:** `POST /run` with `{"agent": <agents[].id>, "input": {<argument>: <value>}}` (`validate_run_request`). The server writes this JSON to the command's standard input.
- **Response:** the command writes one JSON object to standard output with the fields `run_id`, `status` (`ok` or `error`), `outcome`, `reason`, `output`, `diagnostics` (a list of text), `trace_id` and `message` (`RUN_RESPONSE_FIELDS`, `validate_run_response`). Text fields may be `null`. The response is relayed when it is valid, whatever the exit code; otherwise the browser gets 502 with the exit code and the end of standard error.
- **Checks:** the `Host` check of `dev`, then `Origin` must be this server, the `X-Tystio-Run-Token` header (`RUN_TOKEN_HEADER`) must match the token made at start, `Content-Type` must be `application/json`, and the body must declare a length of at most 1 MiB. One run happens at a time (a second gets 409), a run that exceeds the timeout gets 504, and a response larger than 4 MiB gets 502.
- **Framing:** the server sends the page with `Content-Security-Policy: frame-ancestors 'none'` and `X-Frame-Options: DENY`, so no web page can embed the viewer and lure a click on the run button. The HTML from `viewer_html()` carries no such limit when another server hosts it.
- `ManifestSource(command, root)` regenerates `/manifest.json` by running `command` in `root` when a `.py` file changes. `manifest_command(references, version, *, all_functions=False)` is the command `dev` uses.

</details>

<details>
<summary><b>Namespace package</b></summary>

<br>

`tystio` is a namespace package (PEP 420) shared by several distributions. This distribution contains only `tystio/viewer` and has no `tystio/__init__.py`, so it imports cleanly next to `tystio-agent` (`tystio.agent`) under the same `tystio`.

</details>

<details>
<summary><b>Tests and releases</b></summary>

<br>

- Tests never import `tystio.agent`. A subprocess test checks that the `manifest` command works from the source tree alone, without `site-packages` (`tests/test_isolation.py`). `tests/test_dependencies.py` pins that the package imports only the standard library and itself, that its dependencies are empty, and that the shared namespace `src/tystio` has no `__init__.py`.
- `.github/workflows/ci.yml` runs `make quality` on Python 3.12, 3.13 and 3.14 for every pull request and every push to `main`, and its `structure` job runs this repository's GitHub Action on `tests/sample_agents.py`.
- `.github/workflows/publish.yml` runs on `v*` tags. It stops unless the tag matches the version in `pyproject.toml` and the tagged commit is on `main`, then runs `make quality` and `uv build` and uploads to TestPyPI and PyPI. Every action in it is pinned to a commit. It uses Trusted Publishing without tokens, so this repository, `publish.yml` and the environment names (`testpypi`, `pypi`) must first be registered as trusted publishers on PyPI and TestPyPI. Before the first release of a project name, such as `tystio-viewer` 0.3.0, it is registered as a pending publisher, because the project does not exist yet.
- The sdist contains only `src/tystio`, `tests`, `README.md`, `LICENSE` and `pyproject.toml`. The wheel contains only `tystio/viewer`.

</details>

<br>

## License

[Apache License 2.0](https://github.com/motif-agent/motif-viewer/blob/main/LICENSE)

<br>

<div align="center">

<img src="https://raw.githubusercontent.com/motif-agent/motif-viewer/main/.github/assets/logo.svg" alt="tystio viewer logo" width="56">

<p><b>See the shape of your agent.</b></p>

<p><sub>If tystio viewer helped you understand an agent, a star helps other developers find it.</sub></p>

<p>
<a href="https://github.com/motif-agent/motif-viewer"><b>Star on GitHub</b></a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="https://motif-agent.github.io/motif-agent">Docs</a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="https://pypi.org/project/tystio-viewer/">PyPI</a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="https://github.com/motif-agent/motif-viewer/issues">Issues</a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="https://github.com/motif-agent/motif-agent">tystio-agent</a>
</p>

</div>
