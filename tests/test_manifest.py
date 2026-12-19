from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

import sample_agents
from tystio.viewer import ManifestError, agent, build_manifest, step

HERE = Path(__file__).resolve().parent
MANIFEST_KEYS = {
    "schema_version",
    "generated_at",
    "version",
    "agents",
    "nodes",
    "slots",
    "edges",
    "diagnostics",
}
NODE_KEYS = {
    "id",
    "kind",
    "name",
    "role",
    "description",
    "grants",
    "requires",
    "route",
    "dimension",
    "location",
    "interface",
    "calls",
    "permission",
}


def manifest_of(*agents: Any) -> dict[str, Any]:
    return build_manifest(list(agents), root=HERE)


def edges_of(manifest: dict[str, Any]) -> dict[tuple[str, str], str]:
    return {(e["from"], e["to"]): e["certainty"] for e in manifest["edges"]}


def node(name: str) -> str:
    return f"sample_agents.{name}"


def test_the_manifest_follows_schema_v1_without_a_release_policy() -> None:
    manifest = manifest_of(sample_agents.rag)
    assert set(manifest) == MANIFEST_KEYS
    assert manifest["schema_version"] == "1"
    assert manifest["slots"] == []
    assert all(set(record) == NODE_KEYS for record in manifest["nodes"])


def test_marks_become_nodes_with_their_kind_name_and_description() -> None:
    nodes = {n["id"]: n for n in manifest_of(sample_agents.rag)["nodes"]}
    assert nodes[node("rag")]["kind"] == "agent"
    assert nodes[node("rag")]["description"] == "질문에 답한다"
    assert nodes[node("draft")]["kind"] == "step"
    assert nodes[node("search_docs")]["kind"] == "tool"
    assert nodes[node("ask_llm")]["kind"] == "model"
    assert nodes[node("ask_llm")]["name"] == "claude"
    assert nodes[node("draft")]["location"] == {"file": "sample_agents.py", "line": 40}


def test_calls_through_unmarked_project_helpers_still_connect_the_marked_nodes() -> None:
    edges = edges_of(manifest_of(sample_agents.rag))
    assert edges[(node("draft"), node("search_docs"))] == "confirmed"
    assert edges[(node("draft"), node("ask_llm"))] == "confirmed"
    assert not any(node("build_prompt") in pair for pair in edges)


def test_calls_after_an_early_return_or_inside_a_branch_are_possible() -> None:
    manifest = manifest_of(sample_agents.rag)
    edges = edges_of(manifest)
    assert edges[(node("rag"), node("fallback"))] == "possible"
    assert edges[(node("rag"), node("draft"))] == "possible"
    codes = {(d["code"], d["node_id"]) for d in manifest["diagnostics"]}
    assert ("conditional_call", node("fallback")) in codes


def test_dynamic_dispatch_is_drawn_as_unresolved_and_reported() -> None:
    manifest = manifest_of(sample_agents.rag)
    edges = edges_of(manifest)
    assert edges[(node("rag"), "unresolved:ROUTES[question]")] == "unresolved"
    assert edges[(node("rag"), "unresolved:handler")] == "unresolved"
    warnings = [d for d in manifest["diagnostics"] if d["code"] == "dynamic_dispatch"]
    assert {d["node_id"] for d in warnings} == {node("rag")}
    assert any("sample_agents.py:63" in d["message"] for d in warnings)


def test_a_marked_node_passed_as_an_argument_is_a_possible_edge() -> None:
    assert edges_of(manifest_of(sample_agents.rag))[(node("rag"), node("calculator"))] == "possible"


def test_tools_and_models_are_leaves_and_methods_on_local_objects_are_ignored() -> None:
    edges = edges_of(manifest_of(sample_agents.rag))
    assert not any(source in {node("search_docs"), node("ask_llm")} for source, _ in edges)
    assert not any("client" in target for _, target in edges)


def test_methods_are_resolved_through_self_and_a_fresh_instance() -> None:
    edges = edges_of(manifest_of(sample_agents.planner))
    assert edges == {
        (node("planner"), node("Planner.plan")): "confirmed",
        (node("Planner.plan"), node("Planner.refine")): "confirmed",
    }


def test_an_unmarked_entry_is_an_agent_and_recursive_helpers_terminate() -> None:
    manifest = manifest_of(sample_agents.plain_agent)
    assert manifest["agents"] == [
        {
            "id": "plain_agent",
            "node_id": node("plain_agent"),
            "entrypoint": "sample_agents:plain_agent",
            "requires": [],
        }
    ]
    assert edges_of(manifest)[(node("plain_agent"), node("summarize"))] == "confirmed"


def test_project_functions_outside_the_root_are_not_followed(tmp_path: Path) -> None:
    edges = edges_of(build_manifest([sample_agents.rag], root=tmp_path))
    assert (node("draft"), node("search_docs")) not in edges


def test_an_entry_marked_as_another_kind_is_refused() -> None:
    with pytest.raises(ManifestError, match="manifest.py: agents: .* is a step node"):
        manifest_of(sample_agents.draft)


def test_two_entries_with_the_same_name_are_refused() -> None:
    with pytest.raises(ManifestError, match="duplicate agent name rag"):
        manifest_of(sample_agents.rag, sample_agents.rag)


def test_an_entry_without_source_is_reported() -> None:
    namespace: dict[str, Any] = {"step": step}
    exec(
        compile("def generated(question):\n    return question\n", "<generated>", "exec"), namespace
    )
    manifest = manifest_of(namespace["generated"])
    assert [d["code"] for d in manifest["diagnostics"]] == ["source_unavailable"]
    assert manifest["nodes"][0]["location"] is None


def test_the_same_code_gives_the_same_manifest() -> None:
    moment = datetime(2026, 11, 26, tzinfo=UTC)
    first = build_manifest([sample_agents.rag], root=HERE, generated_at=moment, version="1.0")
    second = build_manifest([sample_agents.rag], root=HERE, generated_at=moment, version="1.0")
    assert first == second
    assert first["generated_at"] == "2026-11-26T00:00:00+00:00"
    assert first["version"] == "1.0"


def test_nodes_carry_their_interface_as_written_in_the_source() -> None:
    nodes = {n["id"]: n for n in manifest_of(sample_agents.rag)["nodes"]}
    assert nodes[node("search_docs")]["interface"] == {
        "text": "(query: str) -> list[str]",
        "parameters": [
            {"name": "query", "kind": "positional", "annotation": "str", "default": None}
        ],
        "returns": "list[str]",
    }


def test_the_interface_lists_every_parameter_kind_and_default_text() -> None:
    @agent
    def shaped(a: int, /, b, *rest: str, c: str = "x", **extra: object):  # type: ignore[no-untyped-def]
        return None

    interface = manifest_of(shaped)["nodes"][0]["interface"]
    assert interface["text"] == "(a: int, /, b, *rest: str, c: str='x', **extra: object)"
    assert interface["returns"] is None
    assert [
        (p["name"], p["kind"], p["annotation"], p["default"]) for p in interface["parameters"]
    ] == [
        ("a", "positional_only", "int", None),
        ("b", "positional", None, None),
        ("rest", "variadic_positional", "str", None),
        ("c", "keyword_only", "str", "'x'"),
        ("extra", "variadic_keyword", "object", None),
    ]


def test_every_reached_project_function_becomes_a_node_when_asked() -> None:
    manifest = build_manifest([sample_agents.rag], root=HERE, all_functions=True)
    kinds = {n["id"]: n["kind"] for n in manifest["nodes"]}
    edges = edges_of(manifest)
    assert kinds[node("build_prompt")] == "function"
    assert kinds[node("run_with")] == "function"
    assert edges[(node("draft"), node("build_prompt"))] == "confirmed"
    assert edges[(node("build_prompt"), node("search_docs"))] == "confirmed"
    assert (node("draft"), node("search_docs")) not in edges
    assert edges[(node("rag"), node("run_with"))] == "possible"


def test_recursive_functions_are_drawn_once_with_their_cycle() -> None:
    manifest = build_manifest([sample_agents.plain_agent], root=HERE, all_functions=True)
    assert edges_of(manifest) == {
        (node("plain_agent"), node("ping")): "confirmed",
        (node("plain_agent"), node("summarize")): "confirmed",
        (node("ping"), node("pong")): "possible",
        (node("pong"), node("ping")): "confirmed",
        (node("summarize"), node("ask_llm")): "confirmed",
    }
    assert [n["id"] for n in manifest["nodes"]].count(node("ping")) == 1


def test_functions_outside_the_root_stay_hidden_when_every_function_is_drawn(
    tmp_path: Path,
) -> None:
    manifest = build_manifest([sample_agents.plain_agent], root=tmp_path, all_functions=True)
    assert {n["kind"] for n in manifest["nodes"]} == {"agent", "step", "model"}
