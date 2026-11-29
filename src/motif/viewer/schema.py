from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from motif.viewer.analysis import CERTAINTY_RANK, Certainty

__all__ = [
    "LEVEL_RANK",
    "MANIFEST_SCHEMA_VERSION",
    "NODE_FIELDS",
    "UNRESOLVED_TARGET_PREFIX",
    "Diagnostic",
    "ManifestError",
    "node_record",
    "strengthen_edge",
    "validate_manifest",
]

MANIFEST_SCHEMA_VERSION = "1"
UNRESOLVED_TARGET_PREFIX = "unresolved:"
LEVEL_RANK = {"error": 0, "warning": 1, "info": 2}
MANIFEST_KEYS = (
    "schema_version",
    "generated_at",
    "version",
    "agents",
    "nodes",
    "slots",
    "edges",
    "diagnostics",
)
LIST_KEYS = ("agents", "nodes", "slots", "edges", "diagnostics")
NODE_FIELDS = (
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
)
OPTIONAL_NODE_FIELDS: dict[str, Callable[[], Any]] = {
    "role": lambda: None,
    "description": lambda: None,
    "grants": list,
    "requires": list,
    "route": lambda: None,
    "dimension": lambda: None,
    "location": lambda: None,
    "interface": lambda: None,
    "calls": lambda: None,
    "permission": lambda: None,
}


class ManifestError(Exception): ...


@dataclass(frozen=True)
class Diagnostic:
    level: str
    code: str
    message: str
    node_id: str | None

    def record(self) -> dict[str, Any]:
        return {
            "level": self.level,
            "code": self.code,
            "message": self.message,
            "node_id": self.node_id,
        }

    def order(self) -> tuple[int, str, str, str]:
        return (LEVEL_RANK[self.level], self.code, self.node_id or "", self.message)


def node_record(**fields: Any) -> dict[str, Any]:
    unknown = sorted(set(fields) - set(NODE_FIELDS))
    if unknown:
        raise ManifestError(f"motif/viewer/schema.py: node: unknown field {', '.join(unknown)}")
    missing = [
        name for name in NODE_FIELDS if name not in fields and name not in OPTIONAL_NODE_FIELDS
    ]
    if missing:
        raise ManifestError(f"motif/viewer/schema.py: node: missing field {', '.join(missing)}")
    return {
        name: fields[name] if name in fields else OPTIONAL_NODE_FIELDS[name]()
        for name in NODE_FIELDS
    }


def strengthen_edge(
    edges: dict[tuple[str, str], Certainty], source: str, target: str, certainty: Certainty
) -> None:
    current = edges.get((source, target))
    if current is None or CERTAINTY_RANK[certainty] > CERTAINTY_RANK[current]:
        edges[(source, target)] = certainty


def _problems(manifest: Any) -> list[str]:
    if not isinstance(manifest, dict):
        return ["not a JSON object"]
    problems = [f"missing key {key}" for key in MANIFEST_KEYS if key not in manifest]
    if manifest.get("schema_version", MANIFEST_SCHEMA_VERSION) != MANIFEST_SCHEMA_VERSION:
        problems.append(f"schema_version {manifest['schema_version']!r} is not supported")
    for key in LIST_KEYS:
        if key in manifest and not isinstance(manifest[key], list):
            problems.append(f"{key} must be a list")
    if problems:
        return problems
    for node in manifest["nodes"]:
        if not isinstance(node, dict):
            problems.append("node is not an object")
            continue
        problems.extend(
            f"node {node.get('id')!r} missing field {name}"
            for name in NODE_FIELDS
            if name not in node
        )
    for index, edge in enumerate(manifest["edges"]):
        if not isinstance(edge, dict):
            problems.append(f"edge {index} is not an object")
        elif edge.get("certainty") not in set(Certainty):
            problems.append(
                f"edge {edge.get('from')!r}->{edge.get('to')!r} "
                f"has certainty {edge.get('certainty')!r}"
            )
    for index, record in enumerate(manifest["diagnostics"]):
        if not isinstance(record, dict):
            problems.append(f"diagnostic {index} is not an object")
        elif record.get("level") not in LEVEL_RANK:
            problems.append(f"diagnostic {record.get('code')!r} has level {record.get('level')!r}")
    return problems


def validate_manifest(manifest: Any) -> None:
    problems = _problems(manifest)
    if problems:
        raise ManifestError(f"motif/viewer/schema.py: manifest: {'; '.join(problems)}")
