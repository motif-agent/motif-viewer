import ast
import inspect
import sys
from collections.abc import Iterator, Sequence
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
    first_line_of,
    interface_of,
    interface_of_definition,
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
FRAMEWORK_TOOL_DECORATORS = frozenset(
    {
        ("agents", "function_tool"),
        ("crewai", "tool"),
        ("langchain_core", "tool"),
        ("mcp", "tool"),
        ("pydantic_ai", "tool"),
        ("pydantic_ai", "tool_plain"),
    }
)
FRAMEWORK_AGENT_CLASSES = frozenset(
    {
        ("agents", "Agent"),
        ("crewai", "Agent"),
        ("crewai", "Crew"),
        ("pydantic_ai", "Agent"),
    }
)
FRAMEWORK_PACKAGES = frozenset(
    package for package, _ in FRAMEWORK_TOOL_DECORATORS | FRAMEWORK_AGENT_CLASSES
)
FRAMEWORK_MEMBER_LISTS = ("tools", "handoffs", "agents")


@dataclass(frozen=True)
class Node:
    node_id: str
    kind: NodeKind
    name: str
    description: str | None
    target: Any = field(compare=False)
    site: tuple[str, int] | None = field(default=None, compare=False)
    definition: FunctionNode | None = field(default=None, compare=False)
    binding: str | None = field(default=None, compare=False)

    def entrypoint(self) -> str:
        return self.binding or f"{self.target.__module__}:{self.target.__qualname__}"

    def record(self, root: Path) -> dict[str, Any]:
        if self.site is None:
            location = location_of(self.target, root)
            interface = interface_of(self.target)
        else:
            file, line = self.site
            location = {"file": display_path(file, root), "line": line}
            interface = (
                None if self.definition is None else interface_of_definition(self.definition)
            )
        return node_record(
            id=self.node_id,
            kind=str(self.kind),
            name=self.name,
            description=self.description,
            location=location,
            interface=interface,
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


def package_of(value: object) -> str | None:
    module = getattr(value, "__module__", None)
    return module.partition(".")[0] if isinstance(module, str) else None


def is_framework_tool(definition: FunctionNode, namespace: dict[str, Any]) -> bool:
    for decorator in definition.decorator_list:
        callee = decorator.func if isinstance(decorator, ast.Call) else decorator
        path = dotted_path(callee)
        if not path or path[0] not in namespace:
            continue
        found, value = resolve_attributes(namespace[path[0]], path[1:])
        if inspect.ismethod(value):
            value = value.__func__
        name = getattr(value, "__name__", None)
        if (
            found
            and isinstance(name, str)
            and (package_of(value), name) in FRAMEWORK_TOOL_DECORATORS
        ):
            return True
    return False


def summary_of(definition: FunctionNode) -> str | None:
    docstring = ast.get_docstring(definition)
    return docstring.strip().splitlines()[0] if docstring and docstring.strip() else None


def framework_tool_node(
    node_id: str, target: Any, definition: FunctionNode, file: str | None = None
) -> Node:
    site = None if file is None else (file, first_line_of(definition))
    return Node(
        node_id, NodeKind.TOOL, definition.name, summary_of(definition), target, site, definition
    )


def is_framework_agent(value: object) -> bool:
    return any(
        (package_of(cls), cls.__name__) in FRAMEWORK_AGENT_CLASSES for cls in type(value).__mro__
    )


def attribute_of(value: object, name: str) -> object:
    try:
        return getattr(value, name, None)
    except Exception:
        return None


def framework_members(agent: object) -> list[object]:
    members: list[object] = []
    for name in FRAMEWORK_MEMBER_LISTS:
        value = attribute_of(agent, name)
        if isinstance(value, list | tuple):
            members.extend(value)
    toolsets = attribute_of(agent, "toolsets")
    for toolset in toolsets if isinstance(toolsets, list | tuple) else ():
        tools = attribute_of(toolset, "tools")
        if isinstance(tools, dict):
            members.extend(attribute_of(tool, "function") or tool for tool in tools.values())
    return members


def assignment_line(statements: list[ast.stmt], name: str) -> int | None:
    line = None
    for statement in statements:
        targets = (
            statement.targets
            if isinstance(statement, ast.Assign)
            else [statement.target]
            if isinstance(statement, ast.AnnAssign)
            else []
        )
        if any(isinstance(target, ast.Name) and target.id == name for target in targets):
            line = statement.lineno
    return line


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
        self._bound: dict[int, tuple[object, Node | None]] = {}

    def add(self, node: Node) -> None:
        if node.node_id in self.nodes:
            return
        self.nodes[node.node_id] = node
        if node.kind in FOLLOWED_KINDS:
            self._pending.append(node)

    def node_for(self, value: object) -> Node | None:
        mark = mark_of(value)
        if mark is not None:
            return node_of(value, mark)
        function = self._project_function(value)
        if function is None:
            return self._bound_object(value)
        definition = self._function_node(function)
        if definition is not None and is_framework_tool(definition, function.__globals__):
            return framework_tool_node(node_id_of(function), function, definition)
        if self.all_functions:
            return node_of(function, NodeMark(NodeKind.FUNCTION))
        return None

    def entry_node(self, value: object) -> Node:
        if is_framework_agent(value):
            node = self._bound_object(value)
            if node is None:
                raise ManifestError(
                    f"motif/viewer/manifest.py: agents: {type(value).__qualname__} object "
                    "is not bound to a name in a project module"
                )
            return node
        mark = mark_of(value) or NodeMark(NodeKind.AGENT)
        node = node_of(value, mark)
        if node.kind is not NodeKind.AGENT:
            raise ManifestError(
                f"motif/viewer/manifest.py: agents: {node.node_id} is a {node.kind} node, "
                "not an agent"
            )
        return node

    def _framework_owner(self, function: Any, path: tuple[str, ...]) -> object:
        if len(path) < 2:
            return None
        found, owner = self._resolve(function, path[:-1])
        return owner if found and self._bound_object(owner) is not None else None

    def _bound_object(self, value: object) -> Node | None:
        if package_of(type(value)) not in FRAMEWORK_PACKAGES and not is_framework_agent(value):
            return None
        cached = self._bound.get(id(value))
        if cached is None or cached[0] is not value:
            cached = (value, self._find_bound_object(value))
            self._bound[id(value)] = cached
        return cached[1]

    def _bindings(self, value: object) -> Iterator[tuple[str, str, str, dict[str, Any]]]:
        for module_name, module in sorted(sys.modules.copy().items()):
            file = getattr(module, "__file__", None)
            if not isinstance(file, str) or not self._is_project_file(file):
                continue
            namespace = vars(module)
            for name in sorted(name for name, bound in list(namespace.items()) if bound is value):
                yield module_name, name, file, namespace

    def _find_bound_object(self, value: object) -> Node | None:
        agent = is_framework_agent(value)
        fallback = None
        for module_name, name, file, namespace in self._bindings(value):
            tree = self._tree(file)
            statements = [] if tree is None else tree.body
            node_id = f"{module_name}.{name}"
            if agent:
                line = assignment_line(statements, name)
                node = Node(
                    node_id,
                    NodeKind.AGENT,
                    name,
                    None,
                    value,
                    None if line is None else (file, line),
                    binding=f"{module_name}:{name}",
                )
                if line is not None:
                    return node
                fallback = fallback or node
                continue
            for statement in statements:
                if (
                    isinstance(statement, FunctionNode)
                    and statement.name == name
                    and is_framework_tool(statement, namespace)
                ):
                    return framework_tool_node(node_id, value, statement, file)
        return fallback

    def edge(self, source: str, target: str, certainty: Certainty) -> None:
        strengthen_edge(self.edges, source, target, certainty)

    def report(self, level: str, code: str, message: str, node_id: str | None) -> None:
        self.diagnostics.add(Diagnostic(level, code, message, node_id))

    def follow(self) -> None:
        while self._pending:
            node = self._pending.pop(0)
            if is_framework_agent(node.target):
                self._expand(node)
            elif not self._walk(node, node.target, False, frozenset()):
                self.report(
                    "warning",
                    "source_unavailable",
                    f"The source of {node.name} could not be read, so its calls were not analyzed.",
                    node.node_id,
                )

    def _expand(self, node: Node) -> None:
        for member in framework_members(node.target):
            member_node = self.node_for(member)
            if member_node is not None and member_node.node_id != node.node_id:
                self.add(member_node)
                self.edge(node.node_id, member_node.node_id, Certainty.POSSIBLE)

    def _function_node(self, function: Any) -> FunctionNode | None:
        code = getattr(function, "__code__", None)
        try:
            file = inspect.getsourcefile(function)
        except TypeError:
            return None
        if file is None or code is None:
            return None
        tree = self._tree(file)
        return None if tree is None else find_function(tree, function.__name__, code.co_firstlineno)

    def _tree(self, file: str) -> ast.Module | None:
        if file not in self._trees:
            try:
                self._trees[file] = ast.parse(Path(file).read_text(encoding="utf-8"), file)
            except (OSError, SyntaxError, UnicodeDecodeError):
                self._trees[file] = None
        return self._trees[file]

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
            owner = self._framework_owner(function, path)
            self._reach(caller, value if owner is None else owner, certainty, conditional, visited)
        elif self._is_dynamic(function, call.func, path):
            expression = ast.unparse(call.func)
            self.edge(
                caller.node_id, f"{UNRESOLVED_TARGET_PREFIX}{expression}", Certainty.UNRESOLVED
            )
            self.report(
                "warning",
                "dynamic_dispatch",
                f"The target of {expression} cannot be determined statically "
                f"({_call_location(function, call, self.root)}).",
                caller.node_id,
            )
        for reference in _referenced_values(call):
            found, referenced = self._resolve(function, dotted_path(reference))
            node = self.node_for(referenced) if found else None
            if node is not None:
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
        node = self.node_for(value)
        if node is not None:
            self.add(node)
            self.edge(caller.node_id, node.node_id, certainty)
            if certainty is Certainty.POSSIBLE:
                self.report(
                    "info",
                    "conditional_call",
                    f"{caller.name} calls {node.name} only inside a branch, loop or "
                    "exception handler.",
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
        return target if self._is_project_file(file) else None

    def _is_project_file(self, file: str) -> bool:
        path = Path(file).resolve()
        inside = path.is_relative_to(self.root)
        return inside and not THIRD_PARTY_DIRECTORIES.intersection(path.parts)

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


def build_manifest(
    agents: Sequence[Any],
    *,
    version: str | None = None,
    root: str | Path | None = None,
    generated_at: datetime | None = None,
    all_functions: bool = False,
) -> dict[str, Any]:
    builder = _Builder(Path(root or Path.cwd()).resolve(), all_functions)
    entries: dict[str, Node] = {}
    for value in agents:
        node = builder.entry_node(value)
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
                "entrypoint": entries[name].entrypoint(),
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
