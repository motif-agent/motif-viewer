import importlib
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from motif.viewer import build_manifest

MISSED_CALLS_APP = """
from dataclasses import dataclass

from motif.viewer import agent, model, tool

TOOLS = {}


class Client:
    @model
    def ask(self, prompt):
        return prompt

    @tool
    def __call__(self, prompt):
        return prompt


class Other:
    def ask(self, prompt):
        return prompt


def make_client():
    return Client()


def make_handler(name):
    return TOOLS[name]


class Base:
    def __init__(self, client: Client, other: "Other"):
        self.client = client
        self.backup = Client()
        self.other = other
        self.history = []
        self.twice = Client()
        self.twice = Other()


class Assistant(Base):
    @agent
    def reply(self, question: str) -> str:
        self.history.append(question)
        self.client.ask(question)
        self.backup(question)
        self.twice.ask(question)
        self.missing.ask(question)
        return self.other.ask(question)


@dataclass
class Settings:
    client: Client
    other: "Other"

    @agent
    def configured(self, question: str) -> str:
        self.client.ask(question)
        return self.other.ask(question)


@agent
def dispatcher(question: str, name: str) -> str:
    getattr(Client(), name)(question)
    TOOLS.get(name)(question)
    make_handler(name)(question)
    return question


@agent
def caller(question: str, given: Client, named: "Client", loose) -> str:
    client = Client()
    client.ask(question)
    given.ask(question)
    named(question)
    annotated: Client = make_client()
    annotated.ask(question)
    changing = Client()
    changing = Other()
    changing.ask(question)
    loose.ask(question)
    make_client().ask(question)
    question.strip().lower()
    open(question).read()
    return str(question).upper()


@agent
def many(question: str) -> str:
    a = b = c = d = e = f = g = h = i = j = make_client()
    a.one(); b.two(); c.three(); d.four(); e.five()
    f.six(); g.seven(); h.eight(); i.nine(); j.ten()
    return question
"""


@pytest.fixture
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Any]:
    (tmp_path / "missed_calls_app.py").write_text(MISSED_CALLS_APP, encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    sys.modules.pop("missed_calls_app", None)
    yield importlib.import_module("missed_calls_app")
    sys.modules.pop("missed_calls_app", None)


def diagnostics_of(manifest: dict[str, Any], code: str) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for record in manifest["diagnostics"]:
        if record["code"] == code:
            found.setdefault(record["node_id"], []).append(record["message"])
    return found


def targets_of(manifest: dict[str, Any], source: str) -> set[str]:
    return {e["to"] for e in manifest["edges"] if e["from"] == f"missed_calls_app.{source}"}


def untracked(manifest: dict[str, Any], source: str) -> str:
    [message] = diagnostics_of(manifest, "untracked_call")[f"missed_calls_app.{source}"]
    return message.split("not followed: ")[1]


def test_calling_the_result_of_a_call_is_dynamic_dispatch(app: Any, tmp_path: Path) -> None:
    manifest = build_manifest([app.dispatcher], root=tmp_path)
    assert targets_of(manifest, "dispatcher") == {
        "unresolved:getattr(Client(), name)",
        "unresolved:TOOLS.get(name)",
        "unresolved:make_handler(name)",
    }
    assert len(diagnostics_of(manifest, "dynamic_dispatch")["missed_calls_app.dispatcher"]) == 3
    assert diagnostics_of(manifest, "untracked_call") == {}


def test_locals_built_by_a_class_or_annotated_with_one_are_followed(
    app: Any, tmp_path: Path
) -> None:
    manifest = build_manifest([app.caller], root=tmp_path)
    assert targets_of(manifest, "caller") == {
        "missed_calls_app.Client.ask",
        "missed_calls_app.Client.__call__",
    }
    assert untracked(manifest, "caller") == (
        "changing.ask (missed_calls_app.py:82), loose.ask (missed_calls_app.py:83), "
        "make_client().ask (missed_calls_app.py:84)."
    )


def test_attributes_set_in_init_or_declared_on_the_class_are_followed(
    app: Any, tmp_path: Path
) -> None:
    manifest = build_manifest([app.Assistant.reply, app.Settings.configured], root=tmp_path)
    assert targets_of(manifest, "Assistant.reply") == {
        "missed_calls_app.Client.ask",
        "missed_calls_app.Client.__call__",
    }
    assert untracked(manifest, "Assistant.reply") == (
        "self.twice.ask (missed_calls_app.py:48), self.missing.ask (missed_calls_app.py:49)."
    )
    assert targets_of(manifest, "Settings.configured") == {"missed_calls_app.Client.ask"}
    assert set(diagnostics_of(manifest, "untracked_call")) == {"missed_calls_app.Assistant.reply"}


def test_a_long_list_of_untracked_calls_is_shortened(app: Any, tmp_path: Path) -> None:
    manifest = build_manifest([app.many], root=tmp_path)
    listed = untracked(manifest, "many")
    assert listed.endswith("h.eight (missed_calls_app.py:94) and 2 more.")
    assert "i.nine" not in listed
