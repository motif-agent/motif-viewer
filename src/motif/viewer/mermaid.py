from collections.abc import Collection, Mapping
from typing import Any

from motif.viewer.schema import UNRESOLVED_TARGET_PREFIX

__all__ = ["mermaid_of"]

SHAPES = {
    "agent": ("([", "])"),
    "tool": ("[[", "]]"),
    "model": ("{{", "}}"),
    "unresolved": (">", "]"),
}
DEFAULT_SHAPE = ("[", "]")
ARROWS = {"confirmed": "-->", "possible": "-.->", "unresolved": "-.->"}
CLASS_STYLES = {
    "agent": "stroke-width:2px",
    "unresolved": "stroke-dasharray:3 3",
    "added": "fill:#dcfce7,stroke:#16a34a,color:#14532d",
    "removed": "fill:#fee2e2,stroke:#dc2626,color:#7f1d1d,stroke-dasharray:4 3",
}
LABEL_LIMIT = 48


def label_text(text: str) -> str:
    shortened = text if len(text) <= LABEL_LIMIT else text[: LABEL_LIMIT - 1] + "…"
    return shortened.replace('"', "#quot;")


def endpoint_kind(endpoint: str, slots: Mapping[str, Any]) -> str:
    if endpoint.startswith(UNRESOLVED_TARGET_PREFIX):
        return "unresolved"
    slot = slots.get(endpoint)
    if isinstance(slot, dict):
        return f"{slot.get('kind', 'unknown')}-slot"
    return "unknown"


def endpoint_label(endpoint: str) -> str:
    if endpoint.startswith(UNRESOLVED_TARGET_PREFIX):
        return endpoint.removeprefix(UNRESOLVED_TARGET_PREFIX)
    return endpoint.rpartition(".")[2] or endpoint


def mermaid_of(
    manifest: Mapping[str, Any],
    *,
    added: Collection[str] = (),
    removed: Mapping[str, Mapping[str, Any]] | None = None,
    removed_edges: Collection[tuple[str, str]] = (),
) -> str:
    entries: dict[str, tuple[str, str]] = {}
    for node in manifest.get("nodes", []):
        entries[str(node["id"])] = (str(node.get("kind", "unknown")), str(node.get("name") or ""))
    for node_id, node in (removed or {}).items():
        entries.setdefault(node_id, (str(node.get("kind", "unknown")), str(node.get("name") or "")))
    slots = {
        str(slot.get("id")): slot for slot in manifest.get("slots", []) if isinstance(slot, dict)
    }
    edges = [(str(e["from"]), str(e["to"]), str(e["certainty"])) for e in manifest.get("edges", [])]
    edges += [(source, target, "removed") for source, target in sorted(removed_edges)]
    for source, target, _ in edges:
        for endpoint in (source, target):
            entries.setdefault(endpoint, (endpoint_kind(endpoint, slots), endpoint_label(endpoint)))
    aliases = {node_id: f"n{index}" for index, node_id in enumerate(sorted(entries))}
    lines = ["flowchart TD"]
    for node_id in sorted(entries):
        kind, name = entries[node_id]
        opening, closing = SHAPES.get(kind, DEFAULT_SHAPE)
        text = label_text(f"{kind}: {name or node_id}")
        lines.append(f'    {aliases[node_id]}{opening}"{text}"{closing}')
    for source, target, certainty in edges:
        arrow = "-.-x" if certainty == "removed" else ARROWS.get(certainty, "-->")
        lines.append(f"    {aliases[source]} {arrow} {aliases[target]}")
    groups: dict[str, list[str]] = {}
    for node_id, (kind, _) in sorted(entries.items()):
        if node_id in (removed or {}):
            group = "removed"
        elif node_id in added:
            group = "added"
        elif kind in ("agent", "unresolved"):
            group = kind
        else:
            continue
        groups.setdefault(group, []).append(aliases[node_id])
    for group, members in groups.items():
        lines.append(f"    classDef {group} {CLASS_STYLES[group]}")
        lines.append(f"    class {','.join(members)} {group}")
    return "\n".join(lines) + "\n"
