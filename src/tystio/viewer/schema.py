from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from tystio.viewer.analysis import CERTAINTY_RANK, Certainty

__all__ = [
    "AGENT_INPUT_FIELDS",
    "LEVEL_RANK",
    "MANIFEST_SCHEMA_VERSION",
    "NODE_FIELDS",
    "RUN_RESPONSE_FIELDS",
    "RUN_STATUSES",
    "UNRESOLVED_TARGET_PREFIX",
    "Diagnostic",
    "ManifestError",
    "RunContractError",
    "node_record",
    "strengthen_edge",
    "validate_manifest",
    "validate_run_request",
    "validate_run_response",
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
AGENT_INPUT_FIELDS = ("name", "annotation", "default")
RUN_REQUEST_FIELDS = ("agent", "input")
RUN_RESPONSE_FIELDS = (
    "run_id",
    "status",
    "outcome",
    "reason",
    "output",
    "diagnostics",
    "trace_id",
    "message",
)
RUN_STATUSES = ("ok", "error")
OPTIONAL_RUN_TEXT_FIELDS = ("run_id", "outcome", "reason", "trace_id", "message")


class ManifestError(Exception): ...


class RunContractError(Exception): ...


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
        raise ManifestError(f"tystio/viewer/schema.py: node: unknown field {', '.join(unknown)}")
    missing = [
        name for name in NODE_FIELDS if name not in fields and name not in OPTIONAL_NODE_FIELDS
    ]
    if missing:
        raise ManifestError(f"tystio/viewer/schema.py: node: missing field {', '.join(missing)}")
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
    for index, agent in enumerate(manifest["agents"]):
        problems.extend(_agent_problems(index, agent))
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


def _agent_problems(index: int, agent: Any) -> list[str]:
    if not isinstance(agent, dict):
        return [f"agent {index} is not an object"]
    inputs = agent.get("inputs")
    if inputs is None:
        return []
    label = f"agent {agent.get('id')!r} inputs"
    if not isinstance(inputs, list):
        return [f"{label} must be a list"]
    problems: list[str] = []
    for position, entry in enumerate(inputs):
        if not isinstance(entry, dict) or not _is_text(entry.get("name")):
            problems.append(f"{label} {position} needs a text name")
            continue
        problems.extend(
            f"{label} {entry['name']!r} has a non-text {name}"
            for name in AGENT_INPUT_FIELDS[1:]
            if not _is_optional_text(entry.get(name))
        )
    return problems


def _is_text(value: Any) -> bool:
    return isinstance(value, str) and bool(value)


def _is_optional_text(value: Any) -> bool:
    return value is None or isinstance(value, str)


def validate_manifest(manifest: Any) -> None:
    problems = _problems(manifest)
    if problems:
        raise ManifestError(f"tystio/viewer/schema.py: manifest: {'; '.join(problems)}")


def validate_run_request(request: Any) -> None:
    if not isinstance(request, dict):
        raise RunContractError("tystio/viewer/schema.py: run request: not a JSON object")
    unknown = sorted(set(request) - set(RUN_REQUEST_FIELDS))
    problems = [f"unknown field {name}" for name in unknown]
    if not _is_text(request.get("agent")):
        problems.append("agent must be a non-empty text")
    if not isinstance(request.get("input"), dict):
        problems.append("input must be a JSON object")
    if problems:
        raise RunContractError(f"tystio/viewer/schema.py: run request: {'; '.join(problems)}")


def validate_run_response(response: Any) -> None:
    if not isinstance(response, dict):
        raise RunContractError("tystio/viewer/schema.py: run response: not a JSON object")
    problems = [f"missing field {name}" for name in RUN_RESPONSE_FIELDS if name not in response]
    problems += [
        f"unknown field {name}" for name in sorted(set(response) - set(RUN_RESPONSE_FIELDS))
    ]
    if "status" in response and response["status"] not in RUN_STATUSES:
        problems.append(f"status {response['status']!r} is not one of {', '.join(RUN_STATUSES)}")
    problems += [
        f"{name} must be text or null"
        for name in OPTIONAL_RUN_TEXT_FIELDS
        if name in response and not _is_optional_text(response[name])
    ]
    diagnostics = response.get("diagnostics", [])
    if not isinstance(diagnostics, list) or not all(isinstance(d, str) for d in diagnostics):
        problems.append("diagnostics must be a list of text")
    if problems:
        raise RunContractError(f"tystio/viewer/schema.py: run response: {'; '.join(problems)}")
