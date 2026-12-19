from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

import sample_agents
from tystio.viewer import ManifestError, build_manifest
from tystio.viewer.analysis import Certainty
from tystio.viewer.schema import (
    LEVEL_RANK,
    MANIFEST_SCHEMA_VERSION,
    NODE_FIELDS,
    RUN_RESPONSE_FIELDS,
    Diagnostic,
    RunContractError,
    node_record,
    strengthen_edge,
    validate_manifest,
    validate_run_request,
    validate_run_response,
)

HERE = Path(__file__).resolve().parent


def built() -> dict[str, Any]:
    return build_manifest(
        [sample_agents.rag], root=HERE, generated_at=datetime(2026, 1, 1, tzinfo=UTC)
    )


def test_the_schema_constants_are_the_ones_the_viewer_reads() -> None:
    assert MANIFEST_SCHEMA_VERSION == "1"
    assert LEVEL_RANK == {"error": 0, "warning": 1, "info": 2}


def test_a_built_manifest_passes_validation() -> None:
    validate_manifest(built())


def test_node_records_fill_optional_fields_in_schema_order() -> None:
    record = node_record(id="a", kind="agent", name="a", description=None, location=None)
    assert tuple(record) == NODE_FIELDS
    assert record["grants"] == [] and record["requires"] == [] and record["calls"] is None
    assert node_record(id="a", kind="agent", name="a")["grants"] is not record["grants"]


def test_node_records_reject_unknown_fields() -> None:
    with pytest.raises(ManifestError, match="tystio/viewer/schema.py: node: unknown field extra"):
        node_record(id="a", kind="agent", name="a", extra=1)


def test_diagnostics_sort_by_level_then_code_then_node() -> None:
    items = [
        Diagnostic("info", "b", "m", None),
        Diagnostic("error", "z", "m", "n"),
        Diagnostic("error", "a", "m", "n"),
    ]
    ordered = sorted(items, key=Diagnostic.order)
    assert [(d.level, d.code) for d in ordered] == [("error", "a"), ("error", "z"), ("info", "b")]
    assert items[0].record() == {"level": "info", "code": "b", "message": "m", "node_id": None}


def test_the_strongest_certainty_wins_when_an_edge_repeats() -> None:
    edges: dict[tuple[str, str], Certainty] = {}
    strengthen_edge(edges, "a", "b", Certainty.POSSIBLE)
    strengthen_edge(edges, "a", "b", Certainty.CONFIRMED)
    strengthen_edge(edges, "a", "b", Certainty.UNRESOLVED)
    assert edges == {("a", "b"): Certainty.CONFIRMED}


@pytest.mark.parametrize(
    ("mutate", "reason"),
    [
        (lambda m: m.pop("edges"), "missing key edges"),
        (lambda m: m.update(schema_version="2"), "schema_version"),
        (lambda m: m.update(nodes={}), "nodes must be a list"),
        (lambda m: m["nodes"][0].pop("interface"), "node .* missing field interface"),
        (lambda m: m["edges"].append({"from": "a", "to": "b", "certainty": "maybe"}), "certainty"),
        (lambda m: m["diagnostics"].append({"level": "fatal"}), "diagnostic"),
    ],
)
def test_validation_names_the_broken_part(mutate: Any, reason: str) -> None:
    manifest = built()
    mutate(manifest)
    with pytest.raises(ManifestError, match=f"tystio/viewer/schema.py: manifest: .*{reason}"):
        validate_manifest(manifest)


def test_validation_rejects_a_non_object() -> None:
    with pytest.raises(ManifestError, match="tystio/viewer/schema.py: manifest: not a JSON object"):
        validate_manifest([])


@pytest.mark.parametrize(
    ("key", "reason"),
    [("edges", r"edge 0 is not an object"), ("diagnostics", r"diagnostic 0 is not an object")],
)
def test_validation_reports_a_non_object_edge_or_diagnostic(key: str, reason: str) -> None:
    manifest = built()
    manifest[key] = ["not an object"]
    with pytest.raises(ManifestError, match=rf"^tystio/viewer/schema.py: manifest: {reason}$"):
        validate_manifest(manifest)


def test_agent_inputs_are_optional_and_validated_when_present() -> None:
    manifest = built()
    manifest["agents"][0]["inputs"] = [
        {"name": "question", "annotation": "str", "default": None},
        {"name": "limit", "annotation": None, "default": "3"},
    ]
    validate_manifest(manifest)


@pytest.mark.parametrize(
    ("inputs", "reason"),
    [
        ({"question": "str"}, "agent 'rag' inputs must be a list"),
        ([{"annotation": "str"}], "agent 'rag' inputs 0 needs a text name"),
        (["question"], "agent 'rag' inputs 0 needs a text name"),
        (
            [{"name": "question", "default": 3}],
            "agent 'rag' inputs 'question' has a non-text default",
        ),
    ],
)
def test_malformed_agent_inputs_are_named(inputs: Any, reason: str) -> None:
    manifest = built()
    manifest["agents"][0]["inputs"] = inputs
    with pytest.raises(ManifestError, match=f"^tystio/viewer/schema.py: manifest: {reason}$"):
        validate_manifest(manifest)


def test_an_agent_entry_must_be_an_object() -> None:
    manifest = built()
    manifest["agents"].append("rag")
    with pytest.raises(ManifestError, match="agent 1 is not an object"):
        validate_manifest(manifest)


def test_a_run_request_names_an_agent_and_an_input_object() -> None:
    validate_run_request({"agent": "rag", "input": {"question": "hi"}})


@pytest.mark.parametrize(
    ("request_value", "reason"),
    [
        ([], "not a JSON object"),
        ({"agent": "rag"}, "input must be a JSON object"),
        ({"input": {}}, "agent must be a non-empty text"),
        ({"agent": "rag", "input": {}, "path": "/etc"}, "unknown field path"),
    ],
)
def test_malformed_run_requests_are_named(request_value: Any, reason: str) -> None:
    with pytest.raises(
        RunContractError, match=f"^tystio/viewer/schema.py: run request: .*{reason}"
    ):
        validate_run_request(request_value)


def run_response(**changes: Any) -> dict[str, Any]:
    response: dict[str, Any] = {
        "run_id": "run-1",
        "status": "ok",
        "outcome": "release",
        "reason": None,
        "output": {"answer": 42},
        "diagnostics": ["sources_missing"],
        "trace_id": None,
        "message": None,
    }
    response.update(changes)
    return response


def test_a_run_response_carries_every_field() -> None:
    assert tuple(run_response()) == RUN_RESPONSE_FIELDS
    validate_run_response(run_response())
    validate_run_response(run_response(status="error", run_id=None, message="unknown agent"))


@pytest.mark.parametrize(
    ("response", "reason"),
    [
        ("ok", "not a JSON object"),
        ({"status": "ok"}, "missing field run_id"),
        (run_response(extra=1), "unknown field extra"),
        (run_response(status="done"), "status 'done' is not one of ok, error"),
        (run_response(trace_id=7), "trace_id must be text or null"),
        (run_response(diagnostics="sources_missing"), "diagnostics must be a list of text"),
        (run_response(diagnostics=[1]), "diagnostics must be a list of text"),
    ],
)
def test_malformed_run_responses_are_named(response: Any, reason: str) -> None:
    prefix = "^tystio/viewer/schema.py: run response: "
    with pytest.raises(RunContractError, match=f"{prefix}.*{reason}"):
        validate_run_response(response)
