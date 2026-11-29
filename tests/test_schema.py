from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

import sample_agents
from motif.viewer import ManifestError, build_manifest
from motif.viewer.analysis import Certainty
from motif.viewer.schema import (
    LEVEL_RANK,
    MANIFEST_SCHEMA_VERSION,
    NODE_FIELDS,
    Diagnostic,
    node_record,
    strengthen_edge,
    validate_manifest,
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
    with pytest.raises(ManifestError, match="motif/viewer/schema.py: node: unknown field extra"):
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
    with pytest.raises(ManifestError, match=f"motif/viewer/schema.py: manifest: .*{reason}"):
        validate_manifest(manifest)


def test_validation_rejects_a_non_object() -> None:
    with pytest.raises(ManifestError, match="motif/viewer/schema.py: manifest: not a JSON object"):
        validate_manifest([])


@pytest.mark.parametrize(
    ("key", "reason"),
    [("edges", r"edge 0 is not an object"), ("diagnostics", r"diagnostic 0 is not an object")],
)
def test_validation_reports_a_non_object_edge_or_diagnostic(key: str, reason: str) -> None:
    manifest = built()
    manifest[key] = ["not an object"]
    with pytest.raises(ManifestError, match=rf"^motif/viewer/schema.py: manifest: {reason}$"):
        validate_manifest(manifest)
