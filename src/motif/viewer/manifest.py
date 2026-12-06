import ast
import inspect
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from motif.viewer.analysis import (
    Certainty,
    FunctionNode,
    conditional_calls,
    display_path,
    dotted_path,
    find_function,
    interface_of,
    is_local,
    namespace_of,
    resolve,
    resolve_attributes,
)
from motif.viewer.marks import FOLLOWED_KINDS, NodeKind, NodeMark, mark_of
from motif.viewer.schema import (
    MANIFEST_SCHEMA_VERSION,
    UNRESOLVED_TARGET_PREFIX,
    Diagnostic,
    ManifestError,
    node_record,
    strengthen_edge,
)

THIRD_PARTY_DIRECTORIES = frozenset({"site-packages", "dist-packages"})


@dataclass(frozen=True)
class Node:
    node_id: str
    kind: NodeKind
    name: str
    description: str | None
    target: Any = field(compare=False)

    def record(self, root: Path) -> dict[str, Any]:
        return node_record(
            id=self.node_id,
            kind=str(self.kind),
            name=self.name,
            description=self.description,
            location=location_of(self.target, root),
            interface=interface_of(self.target),
        )


def target_of(value: Any) -> Any:
    if inspect.ismethod(value):
        value = value.__func__
    return inspect.unwrap(value) if callable(value) else value


def node_id_of(target: Any) -> str:
    return f"{target.__module__}.{target.__qualname__}"


def location_of(target: Any, root: Path) -> dict[str, Any] | None:
    try:
        file = inspect.getsourcefile(target)
        _, line = inspect.getsourcelines(target)
    except (OSError, TypeError):
        return None
    return None if file is None else {"file": display_path(file, root), "line": line}


def node_of(value: Any, mark: NodeMark) -> Node:
    target = target_of(value)
    return Node(
        node_id_of(target), mark.kind, mark.name or target.__name__, mark.description, target
    )


def _call_location(function: Any, call: ast.Call, root: Path) -> str:
    try:
        file = inspect.getsourcefile(function)
    except TypeError:
        file = None
    return f"{display_path(file or '?', root)}:{call.lineno}"


def _is_subscript_dispatch(callee: ast.expr) -> bool:
    while isinstance(callee, ast.Attribute):
        callee = callee.value
    return isinstance(callee, ast.Subscript)


def _referenced_values(call: ast.Call) -> Iterator[ast.expr]:
    for value in [*call.args, *(keyword.value for keyword in call.keywords)]:
        if isinstance(value, ast.List | ast.Tuple | ast.Set):
            yield from value.elts
        else:
            yield value


class _Builder:
    def __init__(self, root: Path, all_functions: bool = False) -> None:
        self.root = root
        self.all_functions = all_functions
        self.nodes: dict[str, Node] = {}
        self.edges: dict[tuple[str, str], Certainty] = {}
        self.diagnostics: set[Diagnostic] = set()
        self._pending: list[Node] = []
        self._trees: dict[str, ast.Module | None] = {}

    def add(self, node: Node) -> None:
        if node.node_id in self.nodes:
            return
        self.nodes[node.node_id] = node
        if node.kind in FOLLOWED_KINDS:
            self._pending.append(node)

    def mark_of(self, value: object) -> NodeMark | None:
        mark = mark_of(value)
        if mark is None and self.all_functions and self._project_function(value) is not None:
            return NodeMark(NodeKind.FUNCTION)
        return mark

    def edge(self, source: str, target: str, certainty: Certainty) -> None:
        strengthen_edge(self.edges, source, target, certainty)

    def report(self, level: str, code: str, message: str, node_id: str | None) -> None:
        self.diagnostics.add(Diagnostic(level, code, message, node_id))

    def follow(self) -> None:
        while self._pending:
            node = self._pending.pop(0)
            if not self._walk(node, node.target, False, frozenset()):
                self.report(
                    "warning",
                    "source_unavailable",
                    f"{node.name}의 소스를 읽을 수 없어 호출 관계를 분석하지 못했습니다.",
                    node.node_id,
                )

    def _function_node(self, function: Any) -> FunctionNode | None:
        code = getattr(function, "__code__", None)
        try:
            file = inspect.getsourcefile(function)
        except TypeError:
            return None
        if file is None or code is None:
            return None
        if file not in self._trees:
            try:
                self._trees[file] = ast.parse(Path(file).read_text(encoding="utf-8"), file)
            except (OSError, SyntaxError, UnicodeDecodeError):
                self._trees[file] = None
        tree = self._trees[file]
        return None if tree is None else find_function(tree, function.__name__, code.co_firstlineno)

    def _walk(
        self, caller: Node, function: Any, conditional: bool, visited: frozenset[int]
    ) -> bool:
        function_node = self._function_node(function)
        if function_node is None:
            return False
        visited = visited | {id(function.__code__)}
        for call, inside_condition in conditional_calls(function_node.body, conditional):
            self._call(caller, function, call, inside_condition, visited)
        return True

    def _call(
        self,
        caller: Node,
        function: Any,
        call: ast.Call,
        conditional: bool,
        visited: frozenset[int],
    ) -> None:
        certainty = Certainty.POSSIBLE if conditional else Certainty.CONFIRMED
        path = dotted_path(call.func)
        resolved, value = self._resolve_callee(function, call.func, path)
        if resolved:
            self._reach(caller, value, certainty, conditional, visited)
        elif self._is_dynamic(function, call.func, path):
            expression = ast.unparse(call.func)
            self.edge(
                caller.node_id, f"{UNRESOLVED_TARGET_PREFIX}{expression}", Certainty.UNRESOLVED
            )
            self.report(
                "warning",
                "dynamic_dispatch",
                f"{expression} 호출 대상을 정적으로 확정할 수 없습니다"
                f"({_call_location(function, call, self.root)}).",
                caller.node_id,
            )
        for reference in _referenced_values(call):
            found, referenced = self._resolve(function, dotted_path(reference))
            mark = self.mark_of(referenced) if found else None
            if mark is not None:
                node = node_of(referenced, mark)
                self.add(node)
                self.edge(caller.node_id, node.node_id, Certainty.POSSIBLE)

    def _reach(
        self,
        caller: Node,
        value: object,
        certainty: Certainty,
        conditional: bool,
        visited: frozenset[int],
    ) -> None:
        mark = self.mark_of(value)
        if mark is not None:
            node = node_of(value, mark)
            self.add(node)
            self.edge(caller.node_id, node.node_id, certainty)
            if certainty is Certainty.POSSIBLE:
                self.report(
                    "info",
                    "conditional_call",
                    f"{node.name}는 {caller.name}에서 조건문·반복문·예외 처리 안에서만 호출됩니다.",
                    node.node_id,
                )
            return
        helper = self._project_function(value)
        if helper is not None and id(helper.__code__) not in visited:
            self._walk(caller, helper, conditional, visited)

    def _project_function(self, value: object) -> Any:
        if inspect.ismethod(value):
            value = value.__func__
        if not inspect.isfunction(value):
            return None
        target = inspect.unwrap(value)
        try:
            file = inspect.getsourcefile(target)
        except TypeError:
            return None
        if file is None:
            return None
        path = Path(file).resolve()
        inside = path.is_relative_to(self.root)
        third_party = THIRD_PARTY_DIRECTORIES.intersection(path.parts)
        return target if inside and not third_party else None

    def _resolve_callee(
        self, function: Any, callee: ast.expr, path: tuple[str, ...]
    ) -> tuple[bool, object]:
        if isinstance(callee, ast.Attribute) and isinstance(callee.value, ast.Call):
            found, owner = self._resolve(function, dotted_path(callee.value.func))
            if found and inspect.isclass(owner):
                return resolve_attributes(owner, [callee.attr])
            return False, None
        return self._resolve(function, path)

    def _resolve(self, function: Any, path: tuple[str, ...]) -> tuple[bool, object]:
        if path and len(path) > 1 and is_local(function, path[0]):
            owner = self._owner_of(function, path[0])
            return (False, None) if owner is None else resolve_attributes(owner, path[1:])
        return resolve(function, path)

    def _owner_of(self, function: Any, receiver: str) -> object:
        code = function.__code__
        if code.co_argcount == 0 or code.co_varnames[0] != receiver:
            return None
        parts = function.__qualname__.split(".")
        if len(parts) < 2 or "<locals>" in parts:
            return None
        if parts[0] not in function.__globals__:
            return None
        found, owner = resolve_attributes(function.__globals__[parts[0]], parts[1:-1])
        if not found or not inspect.isclass(owner):
            return None
        declared = owner.__dict__.get(function.__name__)
        return None if isinstance(declared, staticmethod) else owner

    def _is_dynamic(self, function: Any, callee: ast.expr, path: tuple[str, ...]) -> bool:
        if _is_subscript_dispatch(callee):
            return True
        if len(path) != 1:
            return False
        return is_local(function, path[0]) or path[0] not in namespace_of(function)


def entry_node(value: Callable[..., Any]) -> Node:
    mark = mark_of(value) or NodeMark(NodeKind.AGENT)
    node = node_of(value, mark)
    if node.kind is not NodeKind.AGENT:
        raise ManifestError(
            f"motif/viewer/manifest.py: agents: {node.node_id} is a {node.kind} node, not an agent"
        )
    return node


def build_manifest(
    agents: Sequence[Callable[..., Any]],
    *,
    version: str | None = None,
    root: str | Path | None = None,
    generated_at: datetime | None = None,
    all_functions: bool = False,
) -> dict[str, Any]:
    builder = _Builder(Path(root or Path.cwd()).resolve(), all_functions)
    entries: dict[str, Node] = {}
    for value in agents:
        node = entry_node(value)
        if node.name in entries:
            raise ManifestError(
                f"motif/viewer/manifest.py: agents: duplicate agent name {node.name}"
            )
        entries[node.name] = node
        builder.add(node)
    builder.follow()
    moment = generated_at or datetime.now(UTC).replace(microsecond=0)
    return {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "generated_at": moment.isoformat(),
        "version": version,
        "agents": [
            {
                "id": name,
                "node_id": entries[name].node_id,
                "entrypoint": f"{entries[name].target.__module__}:"
                f"{entries[name].target.__qualname__}",
                "requires": [],
            }
            for name in sorted(entries)
        ],
        "nodes": [builder.nodes[node_id].record(builder.root) for node_id in sorted(builder.nodes)],
        "slots": [],
        "edges": [
            {"from": source, "to": target, "certainty": str(certainty)}
            for (source, target), certainty in sorted(builder.edges.items())
        ],
        "diagnostics": [d.record() for d in sorted(builder.diagnostics, key=Diagnostic.order)],
    }
