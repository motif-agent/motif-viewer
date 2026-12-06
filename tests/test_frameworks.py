import importlib
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from motif.viewer import build_manifest

FAKE_PACKAGES = {
    "agents/__init__.py": """
class FunctionTool:
    def __init__(self, name):
        self.name = name


def function_tool(function):
    return FunctionTool(function.__name__)


def guardrail(function):
    return FunctionTool(function.__name__)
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


@pytest.fixture
def framework_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    for name, text in {
        **FAKE_PACKAGES,
        "fw_app_tools.py": FRAMEWORK_TOOLS,
        "fw_app.py": FRAMEWORK_APP,
    }.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    names = ("agents", "crewai", "crewai.tools", "mcp", "mcp.server", "fw_app_tools", "fw_app")
    for name in names:
        sys.modules.pop(name, None)
    yield importlib.import_module("fw_app").answer
    for name in names:
        sys.modules.pop(name, None)


def manifest_of(answer: Any, root: Path, **options: Any) -> dict[str, Any]:
    return build_manifest([answer], root=root, **options)


def test_tools_made_by_framework_decorators_become_tool_nodes(
    framework_app: Any, tmp_path: Path
) -> None:
    manifest = manifest_of(framework_app, tmp_path)
    nodes = {n["id"]: n for n in manifest["nodes"]}
    edges = {(e["from"], e["to"]): e["certainty"] for e in manifest["edges"]}
    assert {node_id: n["kind"] for node_id, n in nodes.items()} == {
        "fw_app.answer": "agent",
        "fw_app_tools.files": "tool",
        "fw_app_tools.mail": "tool",
        "fw_app_tools.weather": "tool",
    }
    assert edges == {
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
