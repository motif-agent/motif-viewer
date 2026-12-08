from typing import Any

from motif.viewer.diff import COMMENT_MARKER, diff_manifests


def node(node_id: str, kind: str, **fields: Any) -> dict[str, Any]:
    return {"id": node_id, "kind": kind, "name": node_id.rpartition(".")[2], **fields}


def edge(source: str, target: str, certainty: str = "confirmed") -> dict[str, str]:
    return {"from": source, "to": target, "certainty": certainty}


def manifest(
    nodes: list[dict[str, Any]],
    edges: list[dict[str, str]],
    diagnostics: list[dict[str, Any]] | None = None,
    agents: tuple[str, ...] = ("app.run",),
) -> dict[str, Any]:
    return {
        "agents": [{"id": a.rpartition(".")[2], "node_id": a} for a in agents],
        "nodes": nodes,
        "slots": [],
        "edges": edges,
        "diagnostics": diagnostics or [],
    }


def warning(message: str, node_id: str = "app.run") -> dict[str, Any]:
    return {"level": "warning", "code": "dynamic_call", "node_id": node_id, "message": message}


OLD = manifest(
    [
        node("app.run", "agent"),
        node("app.search", "tool", description="Search."),
        node("app.mail", "tool"),
        node("app.llm", "model", interface={"text": "(prompt: str) -> str"}),
    ],
    [
        edge("app.run", "app.search"),
        edge("app.run", "app.mail"),
        edge("app.run", "app.llm", "possible"),
        edge("app.run", "unresolved:client.ask", "unresolved"),
    ],
    [warning("app.py:10: call through self.client"), warning("app.py:20: gone")],
)
NEW = manifest(
    [
        node("app.run", "agent"),
        node("app.search", "tool", description="Search the web."),
        node("app.llm", "model", interface={"text": "(prompt: str, k: int) -> str"}),
        node("app.shell", "tool"),
    ],
    [
        edge("app.run", "app.search"),
        edge("app.run", "app.llm"),
        edge("app.run", "app.shell", "possible"),
        edge("app.run", "unresolved:client.ask", "unresolved"),
    ],
    [warning("app.py:14: call through self.client"), warning("app.py:30: new | one")],
)


def test_nodes_edges_and_diagnostics_are_compared() -> None:
    difference = diff_manifests(OLD, NEW)
    assert difference.changed
    assert difference.added_nodes == ["app.shell"]
    assert difference.removed_nodes == ["app.mail"]
    assert difference.changed_nodes == {
        "app.llm": ["interface"],
        "app.search": ["description"],
    }
    assert difference.added_edges == {("app.run", "app.shell"): "possible"}
    assert difference.removed_edges == {("app.run", "app.mail"): "confirmed"}
    assert difference.changed_edges == {("app.run", "app.llm"): ("possible", "confirmed")}
    assert difference.added_diagnostics == [("warning", "dynamic_call", "app.py:30: new | one")]
    assert difference.removed_diagnostics == [("warning", "dynamic_call", "app.py:20: gone")]
    assert difference.gained == {"run": ["app.shell"]}
    assert difference.lost == {"run": ["app.mail"]}


def test_the_text_report_lists_every_change() -> None:
    assert diff_manifests(OLD, NEW).text().splitlines() == [
        "Summary: nodes +1 -1 ~2, edges +1 -1 ~1, diagnostics +1 -1",
        "+ tool app.shell",
        "- tool app.mail",
        "~ app.llm: interface",
        "~ app.search: description",
        "+ app.run -> app.shell (possible)",
        "- app.run -> app.mail (confirmed)",
        "~ app.run -> app.llm (possible -> confirmed)",
        "+ agent run can now reach app.shell",
        "- agent run can no longer reach app.mail",
        "+ warning dynamic_call: app.py:30: new | one",
        "- warning dynamic_call: app.py:20: gone",
    ]


def test_the_markdown_report_is_a_pull_request_comment_with_a_graph() -> None:
    lines = diff_manifests(OLD, NEW).markdown().splitlines()
    assert lines[:4] == [COMMENT_MARKER, "### Agent structure changes", "", lines[3]]
    assert "- `run` can now reach `app.shell`" in lines
    assert "- `run` can no longer reach `app.mail`" in lines
    assert "| Added | diagnostic | warning dynamic_call: app.py:30: new \\| one |" in lines
    assert "| Changed | edge | app.run → app.llm (possible → confirmed) |" in lines
    graph = lines[lines.index("```mermaid") + 1 : lines.index("```")]
    assert graph[0] == "flowchart TD"
    assert any("-.-x" in line for line in graph)
    assert any(line.endswith(" removed") for line in graph)
    assert any(line.endswith(" added") for line in graph)


def test_the_json_record_holds_the_same_changes() -> None:
    record = diff_manifests(OLD, NEW).record()
    assert record["changed"] is True
    assert record["nodes"]["added"] == ["app.shell"]
    assert record["edges"]["changed"] == [
        {"from": "app.run", "to": "app.llm", "before": "possible", "after": "confirmed"}
    ]
    assert record["edges"]["removed"] == [
        {"from": "app.run", "to": "app.mail", "certainty": "confirmed"}
    ]
    assert record["diagnostics"]["removed"] == [
        {"level": "warning", "code": "dynamic_call", "message": "app.py:20: gone"}
    ]
    assert record["reachable"] == {"gained": {"run": ["app.shell"]}, "lost": {"run": ["app.mail"]}}


def test_identical_manifests_and_moved_lines_report_no_change() -> None:
    moved = {**OLD, "diagnostics": [warning("app.py:99: call through self.client")]}
    same = {**OLD, "diagnostics": [warning("app.py:1: call through self.client")]}
    difference = diff_manifests(moved, same)
    assert not difference.changed
    assert difference.text() == "No structural changes.\n"
    assert difference.markdown().splitlines()[-1] == "No structural changes in this pull request."


def test_new_agents_count_as_added_nodes_without_reach_changes() -> None:
    old = manifest([], [], agents=())
    difference = diff_manifests(old, NEW)
    assert difference.added_nodes == ["app.llm", "app.run", "app.search", "app.shell"]
    assert difference.gained == {}
    assert (
        difference.text().splitlines()[0] == "Summary: nodes +4 -0, edges +4 -0, diagnostics +2 -0"
    )
    assert "Reachable tools and models" not in difference.markdown()
