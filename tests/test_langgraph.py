import importlib
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from tystio.viewer import build_manifest

FAKE_LANGGRAPH = {
    "langgraph/__init__.py": "",
    "langgraph/graph/__init__.py": """
from langgraph.graph.state import CompiledStateGraph, StateGraph

START = "__start__"
END = "__end__"
""",
    "langgraph/graph/state.py": """
import inspect


class RunnableCallable:
    def __init__(self, function):
        asynchronous = inspect.iscoroutinefunction(function)
        self.func = None if asynchronous else function
        self.afunc = function if asynchronous else None


class StateNodeSpec:
    def __init__(self, runnable, ends):
        self.runnable = runnable
        self.ends = ends


class BranchSpec:
    def __init__(self, path, ends):
        self.path = path
        self.ends = ends


class StateGraph:
    def __init__(self):
        self.nodes = {}
        self.edges = set()
        self.waiting_edges = set()
        self.branches = {}

    def add_node(self, name, action, destinations=()):
        wrapped = hasattr(action, "builder") or hasattr(action, "tools_by_name")
        runnable = action if wrapped else RunnableCallable(action)
        self.nodes[name] = StateNodeSpec(runnable, destinations)

    def add_edge(self, start, end):
        if isinstance(start, list):
            self.waiting_edges.add((tuple(start), end))
        else:
            self.edges.add((start, end))

    def add_conditional_edges(self, source, path, path_map=None):
        self.branches.setdefault(source, {})[path.__name__] = BranchSpec(path, path_map)

    def compile(self):
        return CompiledStateGraph(self)


class CompiledStateGraph:
    def __init__(self, builder):
        self.builder = builder

    def invoke(self, state):
        return state
""",
    "langgraph/prebuilt.py": """
class ToolNode:
    def __init__(self, tools):
        self.tools_by_name = {tool.name: tool for tool in tools}
""",
    "langchain_core/__init__.py": "",
    "langchain_core/tools.py": """
class StructuredTool:
    def __init__(self, function):
        self.name = function.__name__
        self.func = function

    def invoke(self, value):
        return self.func(value)


def tool(function):
    return StructuredTool(function)
""",
}

GRAPH_APP = """
from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode

from tystio.viewer import model


@tool
def search(query: str) -> str:
    return query


@model
def llm(prompt: str) -> str:
    return prompt


def plan(state: dict) -> dict:
    return {"answer": llm(state["question"])}


def act(state: dict) -> dict:
    return {"answer": search.invoke(state["answer"])}


async def finish(state: dict) -> dict:
    return state


def route(state: dict) -> str:
    return "act"


def loose(state: dict) -> str:
    return END


def hand_off(state: dict) -> dict:
    return state


def inner_step(state: dict) -> dict:
    return state


inner = StateGraph()
inner.add_node("inner_step", inner_step)
inner.add_edge(START, "inner_step")
helper = inner.compile()

builder = StateGraph()
builder.add_node("plan", plan)
builder.add_node("act", act)
builder.add_node("tools", ToolNode([search]))
builder.add_node("finish", finish)
builder.add_node("hand_off", hand_off, destinations=("helper", "nested"))
builder.add_node("helper", helper)
builder.add_node("nested", inner.compile())
builder.add_node("measure", len)
builder.add_node("marked", llm)
builder.add_edge(START, "plan")
builder.add_conditional_edges("plan", route, {"act": "act", END: END})
builder.add_edge("act", "tools")
builder.add_edge(["tools", "plan"], "finish")
builder.add_conditional_edges("finish", loose)
builder.add_edge("finish", "measure")
builder.add_edge("measure", "marked")
graph = builder.compile()


def run(question: str) -> dict:
    return graph.invoke({"question": question})
"""

MODULE_NAMES = (
    "langgraph",
    "langgraph.graph",
    "langgraph.graph.state",
    "langgraph.prebuilt",
    "langchain_core",
    "langchain_core.tools",
    "graph_app",
)


@pytest.fixture
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    for name, text in {**FAKE_LANGGRAPH, "graph_app.py": GRAPH_APP}.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    for name in MODULE_NAMES:
        sys.modules.pop(name, None)
    yield importlib.import_module("graph_app")
    for name in MODULE_NAMES:
        sys.modules.pop(name, None)


def edges_of(manifest: dict[str, Any]) -> dict[tuple[str, str], str]:
    return {
        (e["from"].removeprefix("graph_app."), e["to"].removeprefix("graph_app.")): e["certainty"]
        for e in manifest["edges"]
    }


def test_a_compiled_graph_is_an_agent_whose_nodes_are_steps(app: Any, tmp_path: Path) -> None:
    manifest = build_manifest([app.graph], root=tmp_path)
    assert manifest["agents"][0]["entrypoint"] == "graph_app:graph"
    nodes = {n["id"].removeprefix("graph_app."): (n["kind"], n["name"]) for n in manifest["nodes"]}
    assert nodes == {
        "graph": ("agent", "graph"),
        "plan": ("step", "plan"),
        "act": ("step", "act"),
        "graph.tools": ("step", "tools"),
        "finish": ("step", "finish"),
        "hand_off": ("step", "hand_off"),
        "helper": ("agent", "helper"),
        "graph.nested": ("agent", "nested"),
        "inner_step": ("step", "inner_step"),
        "graph.measure": ("step", "measure"),
        "llm": ("model", "llm"),
        "search": ("tool", "search"),
    }


def test_graph_edges_follow_the_graph_and_the_code_in_its_nodes(app: Any, tmp_path: Path) -> None:
    assert edges_of(build_manifest([app.graph], root=tmp_path)) == {
        ("graph", "plan"): "confirmed",
        ("plan", "llm"): "confirmed",
        ("plan", "act"): "possible",
        ("act", "search"): "confirmed",
        ("act", "graph.tools"): "confirmed",
        ("graph.tools", "search"): "possible",
        ("graph.tools", "finish"): "confirmed",
        ("plan", "finish"): "confirmed",
        ("finish", "unresolved:loose"): "unresolved",
        ("finish", "graph.measure"): "confirmed",
        ("graph.measure", "llm"): "confirmed",
        ("hand_off", "helper"): "possible",
        ("hand_off", "graph.nested"): "possible",
        ("helper", "inner_step"): "confirmed",
        ("graph.nested", "inner_step"): "confirmed",
    }


def test_a_conditional_edge_without_destinations_is_reported(app: Any, tmp_path: Path) -> None:
    [warning] = build_manifest([app.graph], root=tmp_path)["diagnostics"]
    assert warning["code"] == "dynamic_dispatch"
    assert warning["node_id"] == "graph_app.finish"
    assert "conditional edge from finish in graph" in warning["message"]


def test_a_function_that_invokes_a_graph_reaches_it(app: Any, tmp_path: Path) -> None:
    edges = edges_of(build_manifest([app.run, app.builder], root=tmp_path))
    assert edges[("run", "graph")] == "confirmed"
    assert edges[("builder", "plan")] == "confirmed"
