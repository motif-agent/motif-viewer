import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from motif.viewer.mermaid import mermaid_of
from motif.viewer.schema import UNRESOLVED_TARGET_PREFIX

__all__ = ["COMMENT_MARKER", "ManifestDiff", "diff_manifests"]

COMMENT_MARKER = "<!-- motif-viewer:structure-diff -->"
COMPARED_NODE_FIELDS = ("kind", "name", "description")
REACHABLE_KINDS = ("tool", "model")
LINE_NUMBER = re.compile(r"(\.py):\d+")

Manifest = Mapping[str, Any]
Edge = tuple[str, str]


def _nodes(manifest: Manifest) -> dict[str, Mapping[str, Any]]:
    return {str(node["id"]): node for node in manifest.get("nodes", [])}


def _edges(manifest: Manifest) -> dict[Edge, str]:
    return {(str(e["from"]), str(e["to"])): str(e["certainty"]) for e in manifest.get("edges", [])}


def _diagnostics(manifest: Manifest) -> dict[tuple[str, str, str, str], tuple[str, str, str]]:
    found = {}
    for record in manifest.get("diagnostics", []):
        level, code, message = (str(record.get(name)) for name in ("level", "code", "message"))
        key = (level, code, str(record.get("node_id")), LINE_NUMBER.sub(r"\1", message))
        found[key] = (level, code, message)
    return found


def _signature(node: Mapping[str, Any]) -> dict[str, Any]:
    interface = node.get("interface")
    text = interface.get("text") if isinstance(interface, dict) else None
    return {**{name: node.get(name) for name in COMPARED_NODE_FIELDS}, "interface": text}


def reachable(manifest: Manifest) -> dict[str, dict[str, set[str]]]:
    nodes = _nodes(manifest)
    following: dict[str, list[str]] = {}
    for source, target in _edges(manifest):
        if not target.startswith(UNRESOLVED_TARGET_PREFIX):
            following.setdefault(source, []).append(target)
    result: dict[str, dict[str, set[str]]] = {}
    for agent in manifest.get("agents", []):
        seen = {str(agent.get("node_id"))}
        pending = list(seen)
        while pending:
            for target in following.get(pending.pop(), []):
                if target not in seen:
                    seen.add(target)
                    pending.append(target)
        result[str(agent.get("id"))] = {
            kind: {node_id for node_id in seen if nodes.get(node_id, {}).get("kind") == kind}
            for kind in REACHABLE_KINDS
        }
    return result


@dataclass(frozen=True)
class ManifestDiff:
    old: Manifest = field(repr=False)
    new: Manifest = field(repr=False)
    added_nodes: list[str]
    removed_nodes: list[str]
    changed_nodes: dict[str, list[str]]
    added_edges: dict[Edge, str]
    removed_edges: dict[Edge, str]
    changed_edges: dict[Edge, tuple[str, str]]
    added_diagnostics: list[tuple[str, str, str]]
    removed_diagnostics: list[tuple[str, str, str]]
    gained: dict[str, list[str]]
    lost: dict[str, list[str]]

    @property
    def changed(self) -> bool:
        return any(
            (
                self.added_nodes,
                self.removed_nodes,
                self.changed_nodes,
                self.added_edges,
                self.removed_edges,
                self.changed_edges,
                self.added_diagnostics,
                self.removed_diagnostics,
            )
        )

    def record(self) -> dict[str, Any]:
        return {
            "changed": self.changed,
            "nodes": {
                "added": self.added_nodes,
                "removed": self.removed_nodes,
                "changed": self.changed_nodes,
            },
            "edges": {
                "added": [_edge_record(edge, c) for edge, c in self.added_edges.items()],
                "removed": [_edge_record(edge, c) for edge, c in self.removed_edges.items()],
                "changed": [
                    {"from": edge[0], "to": edge[1], "before": before, "after": after}
                    for edge, (before, after) in self.changed_edges.items()
                ],
            },
            "diagnostics": {
                "added": [_diagnostic_record(d) for d in self.added_diagnostics],
                "removed": [_diagnostic_record(d) for d in self.removed_diagnostics],
            },
            "reachable": {"gained": self.gained, "lost": self.lost},
        }

    def text(self) -> str:
        if not self.changed:
            return "No structural changes.\n"
        lines = [self._summary()]
        lines += [f"+ {self._node_text(self.new, n)}" for n in self.added_nodes]
        lines += [f"- {self._node_text(self.old, n)}" for n in self.removed_nodes]
        lines += [f"~ {n}: {', '.join(fields)}" for n, fields in self.changed_nodes.items()]
        lines += [f"+ {a} -> {b} ({c})" for (a, b), c in self.added_edges.items()]
        lines += [f"- {a} -> {b} ({c})" for (a, b), c in self.removed_edges.items()]
        lines += [f"~ {a} -> {b} ({x} -> {y})" for (a, b), (x, y) in self.changed_edges.items()]
        for agent, targets in self.gained.items():
            lines.append(f"+ agent {agent} can now reach {', '.join(targets)}")
        for agent, targets in self.lost.items():
            lines.append(f"- agent {agent} can no longer reach {', '.join(targets)}")
        lines += [f"+ {level} {code}: {message}" for level, code, message in self.added_diagnostics]
        lines += [
            f"- {level} {code}: {message}" for level, code, message in self.removed_diagnostics
        ]
        return "\n".join(lines) + "\n"

    def markdown(self) -> str:
        lines = [COMMENT_MARKER, "### Agent structure changes", ""]
        if not self.changed:
            lines.append("No structural changes in this pull request.")
            return "\n".join(lines) + "\n"
        lines += [self._summary(), ""]
        if self.gained or self.lost:
            lines += ["**Reachable tools and models**", ""]
            for agent, targets in self.gained.items():
                lines.append(f"- `{agent}` can now reach {_codes(targets)}")
            for agent, targets in self.lost.items():
                lines.append(f"- `{agent}` can no longer reach {_codes(targets)}")
            lines.append("")
        rows = [("Added", "node", f"{self._node_text(self.new, n)}") for n in self.added_nodes]
        rows += [("Removed", "node", self._node_text(self.old, n)) for n in self.removed_nodes]
        rows += [("Changed", "node", f"{n}: {', '.join(f)}") for n, f in self.changed_nodes.items()]
        rows += [("Added", "edge", f"{a} → {b} ({c})") for (a, b), c in self.added_edges.items()]
        rows += [
            ("Removed", "edge", f"{a} → {b} ({c})") for (a, b), c in self.removed_edges.items()
        ]
        rows += [
            ("Changed", "edge", f"{a} → {b} ({x} → {y})")
            for (a, b), (x, y) in self.changed_edges.items()
        ]
        rows += [
            ("Added", "diagnostic", f"{level} {code}: {message}")
            for level, code, message in self.added_diagnostics
        ]
        rows += [
            ("Removed", "diagnostic", f"{level} {code}: {message}")
            for level, code, message in self.removed_diagnostics
        ]
        lines += ["| Change | Item | Detail |", "|---|---|---|"]
        lines += [f"| {change} | {item} | {_cell(detail)} |" for change, item, detail in rows]
        removed = {n: _nodes(self.old)[n] for n in self.removed_nodes}
        graph = mermaid_of(
            self.new, added=self.added_nodes, removed=removed, removed_edges=self.removed_edges
        )
        lines += [
            "",
            "<details><summary>Graph after this change</summary>",
            "",
            "```mermaid",
            graph.rstrip("\n"),
            "```",
            "",
            "</details>",
        ]
        return "\n".join(lines) + "\n"

    def _summary(self) -> str:
        counts = [
            ("node", len(self.added_nodes), len(self.removed_nodes), len(self.changed_nodes)),
            ("edge", len(self.added_edges), len(self.removed_edges), len(self.changed_edges)),
            ("diagnostic", len(self.added_diagnostics), len(self.removed_diagnostics), 0),
        ]
        parts = [
            f"{label}s +{added} -{removed}" + (f" ~{changed}" if changed else "")
            for label, added, removed, changed in counts
            if added or removed or changed
        ]
        return "Summary: " + ", ".join(parts)

    @staticmethod
    def _node_text(manifest: Manifest, node_id: str) -> str:
        kind = _nodes(manifest).get(node_id, {}).get("kind", "node")
        return f"{kind} {node_id}"


def _edge_record(edge: Edge, certainty: str) -> dict[str, str]:
    return {"from": edge[0], "to": edge[1], "certainty": certainty}


def _diagnostic_record(diagnostic: tuple[str, str, str]) -> dict[str, str]:
    level, code, message = diagnostic
    return {"level": level, "code": code, "message": message}


def _targets(reach: dict[str, set[str]]) -> set[str]:
    return {target for targets in reach.values() for target in targets}


def _codes(values: list[str]) -> str:
    return ", ".join(f"`{value}`" for value in values)


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def diff_manifests(old: Manifest, new: Manifest) -> ManifestDiff:
    old_nodes, new_nodes = _nodes(old), _nodes(new)
    old_edges, new_edges = _edges(old), _edges(new)
    old_diagnostics, new_diagnostics = _diagnostics(old), _diagnostics(new)
    changed_nodes = {}
    for node_id in sorted(old_nodes.keys() & new_nodes.keys()):
        before, after = _signature(old_nodes[node_id]), _signature(new_nodes[node_id])
        fields = [name for name in before if before[name] != after[name]]
        if fields:
            changed_nodes[node_id] = fields
    old_reach, new_reach = reachable(old), reachable(new)
    gained: dict[str, list[str]] = {}
    lost: dict[str, list[str]] = {}
    for agent in sorted(new_reach):
        if agent not in old_reach:
            continue
        old_targets, new_targets = _targets(old_reach[agent]), _targets(new_reach[agent])
        if new_targets - old_targets:
            gained[agent] = sorted(new_targets - old_targets)
        if old_targets - new_targets:
            lost[agent] = sorted(old_targets - new_targets)
    return ManifestDiff(
        old=old,
        new=new,
        added_nodes=sorted(new_nodes.keys() - old_nodes.keys()),
        removed_nodes=sorted(old_nodes.keys() - new_nodes.keys()),
        changed_nodes=changed_nodes,
        added_edges={e: new_edges[e] for e in sorted(new_edges.keys() - old_edges.keys())},
        removed_edges={e: old_edges[e] for e in sorted(old_edges.keys() - new_edges.keys())},
        changed_edges={
            e: (old_edges[e], new_edges[e])
            for e in sorted(old_edges.keys() & new_edges.keys())
            if old_edges[e] != new_edges[e]
        },
        added_diagnostics=sorted(
            new_diagnostics[key] for key in new_diagnostics.keys() - old_diagnostics.keys()
        ),
        removed_diagnostics=sorted(
            old_diagnostics[key] for key in old_diagnostics.keys() - new_diagnostics.keys()
        ),
        gained=gained,
        lost=lost,
    )
