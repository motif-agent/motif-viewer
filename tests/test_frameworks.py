import importlib
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from tystio.viewer import ManifestError, build_manifest

FAKE_PACKAGES = {
    "agents/__init__.py": """
class FunctionTool:
    def __init__(self, name):
        self.name = name


def function_tool(function):
    return FunctionTool(function.__name__)


def guardrail(function):
    return FunctionTool(function.__name__)


class Agent:
    def __init__(self, name, tools=(), handoffs=()):
        self.name = name
        self.tools = list(tools)
        self.handoffs = list(handoffs)


class Runner:
    @staticmethod
    def run(agent, question):
        return question
""",
    "crewai/__init__.py": "",
    "crewai/tools.py": """
class Tool:
    def __init__(self, name, function):
        self.name = name
        self.func = function

    def run(self, *arguments):
        return self.func(*arguments)


def tool(name):
    return lambda function: Tool(name, function)
""",
    "crewai/crew.py": """
class Crew:
    def __init__(self, agents):
        self.agents = agents

    def kickoff(self):
        return None
""",
    "pydantic_ai/__init__.py": """
class Toolset:
    def __init__(self):
        self.tools = {}


class Entry:
    def __init__(self, function):
        self.function = function


class Agent:
    def __init__(self):
        self.toolsets = [Toolset()]

    def tool_plain(self, function):
        self.toolsets[0].tools[function.__name__] = Entry(function)
        return function

    def run_sync(self, question):
        return question

    @property
    def tools(self):
        raise RuntimeError("not available")
""",
    "mcp/__init__.py": "",
    "mcp/server.py": """
class Server:
    def tool(self):
        return lambda function: function
""",
}

FRAMEWORK_TOOLS = '''
from agents import function_tool, guardrail
from crewai.tools import tool as crew_tool
from mcp.server import Server

server = Server()


def tool(function):
    return function


@function_tool
def weather(city: str) -> str:
    """Look up the weather.

    Longer text.
    """
    return city


@crew_tool("Mailer")
def mail(to: str) -> str:
    return to


@server.tool()
def files(path: str) -> str:
    return path


@tool
def homemade(text: str) -> str:
    return text


@guardrail
def checked(text: str) -> str:
    return text
'''

FRAMEWORK_APP = """
from fw_app_tools import checked, files, homemade, mail, weather


def register(*tools):
    return tools


def answer(question: str) -> str:
    register([weather, checked])
    mail.run(question)
    homemade(question)
    return files(question)
"""

FRAMEWORK_AGENTS = """
from agents import Agent, Runner
from crewai.crew import Crew
from pydantic_ai import Agent as TypedAgent

from fw_app_tools import mail, weather

typed = TypedAgent()


@typed.tool_plain
def lookup(term: str) -> str:
    return term


helper = Agent("helper", tools=[weather])
triage: Agent = Agent("triage", handoffs=[helper])
mailer = Agent("mailer", tools=[mail])
crew = Crew([mailer])
unbound = [Agent("nowhere")]


def run_triage(question: str) -> str:
    return Runner.run(triage, question)


def run_typed(question: str) -> str:
    crew.kickoff()
    return typed.run_sync(question)
"""

MODULE_NAMES = (
    "agents",
    "crewai",
    "crewai.crew",
    "crewai.tools",
    "pydantic_ai",
    "mcp",
    "mcp.server",
    "fw_app_tools",
    "fw_app",
    "fw_agents",
)


@pytest.fixture
def framework_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    for name, text in {
        **FAKE_PACKAGES,
        "fw_app_tools.py": FRAMEWORK_TOOLS,
        "fw_app.py": FRAMEWORK_APP,
        "fw_agents.py": FRAMEWORK_AGENTS,
    }.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    for name in MODULE_NAMES:
        sys.modules.pop(name, None)
    importlib.import_module("fw_agents")
    yield importlib.import_module("fw_app").answer
    for name in MODULE_NAMES:
        sys.modules.pop(name, None)


def manifest_of(answer: Any, root: Path, **options: Any) -> dict[str, Any]:
    return build_manifest([answer], root=root, **options)


def edges_of(manifest: dict[str, Any]) -> dict[tuple[str, str], str]:
    return {(e["from"], e["to"]): e["certainty"] for e in manifest["edges"]}


def test_tools_made_by_framework_decorators_become_tool_nodes(
    framework_app: Any, tmp_path: Path
) -> None:
    manifest = manifest_of(framework_app, tmp_path)
    nodes = {n["id"]: n for n in manifest["nodes"]}
    assert {node_id: n["kind"] for node_id, n in nodes.items()} == {
        "fw_app.answer": "agent",
        "fw_app_tools.files": "tool",
        "fw_app_tools.mail": "tool",
        "fw_app_tools.weather": "tool",
    }
    assert edges_of(manifest) == {
        ("fw_app.answer", "fw_app_tools.files"): "confirmed",
        ("fw_app.answer", "fw_app_tools.mail"): "confirmed",
        ("fw_app.answer", "fw_app_tools.weather"): "possible",
    }


def test_a_tool_object_keeps_the_source_of_its_definition(
    framework_app: Any, tmp_path: Path
) -> None:
    nodes = {n["id"]: n for n in manifest_of(framework_app, tmp_path)["nodes"]}
    weather = nodes["fw_app_tools.weather"]
    assert weather["name"] == "weather"
    assert weather["description"] == "Look up the weather."
    assert weather["location"] == {"file": "fw_app_tools.py", "line": 13}
    assert weather["interface"]["text"] == "(city: str) -> str"
    assert nodes["fw_app_tools.files"]["description"] is None


def test_other_decorators_of_the_same_names_stay_plain_functions(
    framework_app: Any, tmp_path: Path
) -> None:
    kinds = {
        n["id"]: n["kind"]
        for n in manifest_of(framework_app, tmp_path, all_functions=True)["nodes"]
    }
    assert kinds["fw_app_tools.homemade"] == "function"
    assert kinds["fw_app_tools.files"] == "tool"
    assert "fw_app_tools.checked" not in kinds


def test_a_framework_agent_object_is_an_entry_with_its_tools_and_handoffs(
    framework_app: Any, tmp_path: Path
) -> None:
    agents = sys.modules["fw_agents"]
    manifest = build_manifest([agents.triage, agents.crew], root=tmp_path)
    assert [(a["id"], a["entrypoint"]) for a in manifest["agents"]] == [
        ("crew", "fw_agents:crew"),
        ("triage", "fw_agents:triage"),
    ]
    nodes = {n["id"]: n for n in manifest["nodes"]}
    assert nodes["fw_agents.triage"]["location"] == {"file": "fw_agents.py", "line": 17}
    assert nodes["fw_agents.triage"]["interface"] is None
    assert edges_of(manifest) == {
        ("fw_agents.triage", "fw_agents.helper"): "possible",
        ("fw_agents.helper", "fw_app_tools.weather"): "possible",
        ("fw_agents.crew", "fw_agents.mailer"): "possible",
        ("fw_agents.mailer", "fw_app_tools.mail"): "possible",
    }
    assert manifest["diagnostics"] == []


def test_an_agent_object_used_inside_a_function_brings_its_tools(
    framework_app: Any, tmp_path: Path
) -> None:
    agents = sys.modules["fw_agents"]
    manifest = build_manifest([agents.run_triage, agents.run_typed], root=tmp_path)
    assert edges_of(manifest) == {
        ("fw_agents.run_triage", "fw_agents.triage"): "possible",
        ("fw_agents.triage", "fw_agents.helper"): "possible",
        ("fw_agents.helper", "fw_app_tools.weather"): "possible",
        ("fw_agents.run_typed", "fw_agents.crew"): "confirmed",
        ("fw_agents.crew", "fw_agents.mailer"): "possible",
        ("fw_agents.mailer", "fw_app_tools.mail"): "possible",
        ("fw_agents.run_typed", "fw_agents.typed"): "confirmed",
        ("fw_agents.typed", "fw_agents.lookup"): "possible",
    }
    kinds = {n["id"]: n["kind"] for n in manifest["nodes"]}
    assert kinds["fw_agents.lookup"] == "tool"


def test_an_agent_object_without_a_project_binding_is_refused(
    framework_app: Any, tmp_path: Path
) -> None:
    agents = sys.modules["fw_agents"]
    with pytest.raises(ManifestError, match="Agent object is not bound to a name"):
        build_manifest([agents.unbound[0]], root=tmp_path)
