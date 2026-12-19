from typing import Any

from tystio.viewer.mermaid import mermaid_of


def node(node_id: str, kind: str, name: str | None = None) -> dict[str, Any]:
    return {"id": node_id, "kind": kind, "name": name if name is not None else node_id}


MANIFEST: dict[str, Any] = {
    "nodes": [
        node("app.run", "agent", "run"),
        node("app.search", "tool", "search"),
        node("app.llm", "model", 'say "hi"'),
        node("app.step", "step", ""),
    ],
    "slots": [{"id": "app.Agent.llm", "kind": "model"}, "ignored"],
    "edges": [
        {"from": "app.run", "to": "app.search", "certainty": "confirmed"},
        {"from": "app.run", "to": "app.llm", "certainty": "possible"},
        {"from": "app.run", "to": "unresolved:client.ask", "certainty": "unresolved"},
        {"from": "app.run", "to": "app.Agent.llm", "certainty": "possible"},
        {"from": "app.run", "to": "app.Ghost.call", "certainty": "strange"},
        {"from": "app.run", "to": "app.step", "certainty": "confirmed"},
    ],
}


def test_a_manifest_becomes_a_flowchart_with_shapes_by_kind() -> None:
    assert mermaid_of(MANIFEST).splitlines() == [
        "flowchart TD",
        '    n0["model-slot: llm"]',
        '    n1["unknown: call"]',
        '    n2{{"model: say #quot;hi#quot;"}}',
        '    n3(["agent: run"])',
        '    n4[["tool: search"]]',
        '    n5["step: app.step"]',
        '    n6>"unresolved: client.ask"]',
        "    n3 --> n4",
        "    n3 -.-> n2",
        "    n3 -.-> n6",
        "    n3 -.-> n0",
        "    n3 --> n1",
        "    n3 --> n5",
        "    classDef agent stroke-width:2px",
        "    class n3 agent",
        "    classDef unresolved stroke-dasharray:3 3",
        "    class n6 unresolved",
    ]


def test_added_and_removed_nodes_and_edges_are_highlighted() -> None:
    text = mermaid_of(
        {"nodes": [node("a", "agent"), node("b", "tool")], "edges": []},
        added=["b"],
        removed={"c": node("c", "tool"), "a": node("a", "agent")},
        removed_edges=[("a", "c")],
    )
    assert "    n0 -.-x n2" in text
    assert "    class n1 added" in text
    assert "    class n0,n2 removed" in text


def test_long_labels_are_shortened() -> None:
    text = mermaid_of({"nodes": [node("x", "tool", "w" * 80)], "edges": []})
    label = text.splitlines()[1]
    assert label.endswith('…"]]')
    assert len(label.split('"')[1]) == 48
