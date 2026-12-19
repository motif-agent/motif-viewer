import ast
import inspect
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from tystio.viewer.analysis import (
    NESTED_SCOPES,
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
from tystio.viewer.marks import FOLLOWED_KINDS, NodeKind, NodeMark, mark_of
from tystio.viewer.schema import (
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
        ("langgraph", "CompiledStateGraph"),
        ("langgraph", "StateGraph"),
        ("pydantic_ai", "Agent"),
    }
)
FRAMEWORK_PACKAGES = frozenset(
    package for package, _ in FRAMEWORK_TOOL_DECORATORS | FRAMEWORK_AGENT_CLASSES
)
FRAMEWORK_MEMBER_LISTS = ("tools", "handoffs", "agents")
BUILTIN_METHOD_NAMES = frozenset(
    name
    for kind in (str, bytes, list, dict, set, tuple, int, float)
    for name in dir(kind)
    if not name.startswith("_")
)
UNTRACKED_CALLS_SHOWN = 8
LANGGRAPH_START = "__start__"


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


def graph_builder(value: object) -> object:
    for cls in type(value).__mro__:
        if package_of(cls) != "langgraph":
            continue
        if cls.__name__ == "StateGraph":
            return value
        if cls.__name__ == "CompiledStateGraph":
            return attribute_of(value, "builder")
    return None


def _mapping(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _items(value: object) -> list[Any]:
    return list(value) if isinstance(value, dict | list | tuple | set | frozenset) else []


def graph_links(builder: object) -> Iterator[tuple[str, str, Certainty]]:
    for source, target in sorted(_items(attribute_of(builder, "edges"))):
        yield source, target, Certainty.CONFIRMED
    for sources, target in sorted(_items(attribute_of(builder, "waiting_edges"))):
        for source in sources:
            yield source, target, Certainty.CONFIRMED
    for name, spec in _mapping(attribute_of(builder, "nodes")).items():
        for target in _items(attribute_of(spec, "ends")):
            yield name, target, Certainty.POSSIBLE
    for source, branches in _mapping(attribute_of(builder, "branches")).items():
        for branch in _mapping(branches).values():
            for target in _mapping(attribute_of(branch, "ends")).values():
                yield source, target, Certainty.POSSIBLE


def graph_unmapped_branches(builder: object) -> Iterator[tuple[str, str]]:
    for source, branches in _mapping(attribute_of(builder, "branches")).items():
        for name, branch in _mapping(branches).items():
            if not isinstance(attribute_of(branch, "ends"), dict):
                yield source, name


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


def _scope_nodes(statements: list[ast.stmt]) -> Iterator[ast.AST]:
    pending: list[ast.AST] = list(statements)
    while pending:
        node = pending.pop()
        yield node
        pending.extend(
            child for child in ast.iter_child_nodes(node) if not isinstance(child, NESTED_SCOPES)
        )


def _class_named(namespace: dict[str, Any], expression: ast.expr) -> type | None:
    path = dotted_path(expression)
    if not path or path[0] not in namespace:
        return None
    found, value = resolve_attributes(namespace[path[0]], path[1:])
    return value if found and inspect.isclass(value) else None


def _assignment_counts(definition: FunctionNode) -> dict[str, int]:
    arguments = definition.args
    counts = {
        argument.arg: 1
        for argument in [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]
    }
    for node in _scope_nodes(definition.body):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            counts[node.id] = counts.get(node.id, 0) + 1
    return counts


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
        self._untracked: dict[str, dict[str, str]] = {}
        self._local_types: dict[int, dict[str, type]] = {}
        self._field_types: dict[int, dict[str, type]] = {}

    def add(self, node: Node, followed: bool = True) -> None:
        if node.node_id in self.nodes:
            return
        self.nodes[node.node_id] = node
        if followed and node.kind in FOLLOWED_KINDS:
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
                    f"tystio/viewer/manifest.py: agents: {type(value).__qualname__} object "
                    "is not bound to a name in a project module"
                )
            return node
        mark = mark_of(value) or NodeMark(NodeKind.AGENT)
        node = node_of(value, mark)
        if node.kind is not NodeKind.AGENT:
            raise ManifestError(
                f"tystio/viewer/manifest.py: agents: {node.node_id} is a {node.kind} node, "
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
        self._report_untracked()

    def _report_untracked(self) -> None:
        for node_id, calls in self._untracked.items():
            shown = [f"{call} ({location})" for call, location in calls.items()][
                :UNTRACKED_CALLS_SHOWN
            ]
            rest = len(calls) - len(shown)
            listed = ", ".join(shown) + (f" and {rest} more" if rest else "")
            self.report(
                "info",
                "untracked_call",
                f"{self.nodes[node_id].name} makes calls whose target cannot be traced "
                f"statically, so they were not followed: {listed}.",
                node_id,
            )

    def _expand(self, node: Node) -> None:
        builder = graph_builder(node.target)
        if builder is not None:
            self._expand_graph(node, builder)
            return
        for member in framework_members(node.target):
            member_node = self.node_for(member)
            if member_node is not None and member_node.node_id != node.node_id:
                self.add(member_node)
                self.edge(node.node_id, member_node.node_id, Certainty.POSSIBLE)

    def _expand_graph(self, graph: Node, builder: object) -> None:
        steps = {LANGGRAPH_START: graph.node_id}
        for name, spec in _mapping(attribute_of(builder, "nodes")).items():
            steps[name] = self._graph_step(graph, name, attribute_of(spec, "runnable"))
        for source, target, certainty in graph_links(builder):
            if source in steps and target in steps:
                self.edge(steps[source], steps[target], certainty)
        for source, branch in graph_unmapped_branches(builder):
            if source in steps:
                self.edge(
                    steps[source], f"{UNRESOLVED_TARGET_PREFIX}{branch}", Certainty.UNRESOLVED
                )
                self.report(
                    "warning",
                    "dynamic_dispatch",
                    f"The target of {branch} cannot be determined statically: the conditional "
                    f"edge from {source} in {graph.name} has neither a path map nor a Literal "
                    "return annotation.",
                    steps[source],
                )

    def _graph_step(self, graph: Node, name: str, runnable: object) -> str:
        node_id = f"{graph.node_id}.{name}"
        if graph_builder(runnable) is not None:
            subgraph = self._bound_object(runnable) or Node(
                node_id, NodeKind.AGENT, name, None, runnable
            )
            self.add(subgraph)
            return subgraph.node_id
        tools = attribute_of(runnable, "tools_by_name")
        if isinstance(tools, dict):
            self.add(Node(node_id, NodeKind.STEP, name, None, runnable), followed=False)
            for tool in tools.values():
                member = self.node_for(tool) or self.node_for(attribute_of(tool, "func"))
                if member is not None:
                    self.add(member)
                    self.edge(node_id, member.node_id, Certainty.POSSIBLE)
            return node_id
        function = attribute_of(runnable, "func")
        if not inspect.isfunction(function):
            function = attribute_of(runnable, "afunc")
        mark = mark_of(function)
        if mark is not None:
            step = node_of(function, mark)
            self.add(step)
            return step.node_id
        project_function = self._project_function(function)
        if project_function is not None:
            step = Node(node_id_of(project_function), NodeKind.STEP, name, None, project_function)
            self.add(step)
            return step.node_id
        self.add(Node(node_id, NodeKind.STEP, name, None, runnable), followed=False)
        return node_id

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
        elif isinstance(call.func, ast.Call) or self._is_dynamic(function, call.func, path):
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
        elif self._is_untracked(function, call.func, path):
            calls = self._untracked.setdefault(caller.node_id, {})
            calls.setdefault(ast.unparse(call.func), _call_location(function, call, self.root))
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
        if path and is_local(function, path[0]):
            owner = self._owner_of(function, path[0]) if len(path) > 1 else None
            if owner is None:
                return self._resolve_on(self._local_types_of(function).get(path[0]), path[1:])
            found, value = resolve_attributes(owner, path[1:])
            if found:
                return found, value
            fields = self._field_types_of(owner) if isinstance(owner, type) else {}
            return self._resolve_on(fields.get(path[1]), path[2:])
        return resolve(function, path)

    @staticmethod
    def _resolve_on(kind: type | None, attributes: tuple[str, ...]) -> tuple[bool, object]:
        if kind is None or not attributes:
            return False, None
        return resolve_attributes(kind, attributes)

    def _local_types_of(self, function: Any) -> dict[str, type]:
        key = id(function.__code__)
        if key not in self._local_types:
            definition = self._function_node(function)
            found = {} if definition is None else self._types_in(function, definition)
            self._local_types[key] = found
        return self._local_types[key]

    def _types_in(self, function: Any, definition: FunctionNode) -> dict[str, type]:
        counts = _assignment_counts(definition)
        arguments = definition.args
        sources: dict[str, ast.expr] = {
            argument.arg: argument.annotation
            for argument in [*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs]
            if argument.annotation is not None
        }
        for node in _scope_nodes(definition.body):
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                sources[node.target.id] = node.annotation
            elif (
                isinstance(node, ast.Assign)
                and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, ast.Call)
            ):
                sources[node.targets[0].id] = node.value.func
        namespace = namespace_of(function)
        types = {}
        for name, source in sources.items():
            kind = _class_named(namespace, source)
            if kind is not None and counts.get(name) == 1:
                types[name] = kind
        return types

    def _field_types_of(self, owner: type) -> dict[str, type]:
        key = id(owner)
        if key not in self._field_types:
            types: dict[str, type] = {}
            for kind in reversed(owner.__mro__):
                types.update(self._initialized_types(kind))
            self._field_types[key] = types
        return self._field_types[key]

    def _initialized_types(self, kind: type) -> dict[str, type]:
        initializer = kind.__dict__.get("__init__")
        if not inspect.isfunction(initializer) or initializer.__code__.co_argcount == 0:
            return {}
        definition = self._function_node(initializer)
        if definition is None:
            return {}
        receiver = initializer.__code__.co_varnames[0]
        parameters = self._local_types_of(initializer)
        namespace = namespace_of(initializer)
        sources: dict[str, list[type | None]] = {}
        for node in _scope_nodes(definition.body):
            if not isinstance(node, ast.Assign):
                continue
            for target in node.targets:
                if (
                    isinstance(target, ast.Attribute)
                    and isinstance(target.value, ast.Name)
                    and target.value.id == receiver
                ):
                    value = node.value
                    if isinstance(value, ast.Call):
                        found = _class_named(namespace, value.func)
                    elif isinstance(value, ast.Name):
                        found = parameters.get(value.id)
                    else:
                        found = None
                    sources.setdefault(target.attr, []).append(found)
        return {
            name: kinds[0]
            for name, kinds in sources.items()
            if len(kinds) == 1 and kinds[0] is not None
        }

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

    def _is_untracked(self, function: Any, callee: ast.expr, path: tuple[str, ...]) -> bool:
        if not isinstance(callee, ast.Attribute):
            return False
        if callee.attr.startswith("__") or callee.attr in BUILTIN_METHOD_NAMES:
            return False
        if path:
            return is_local(function, path[0])
        receiver = callee.value
        if not isinstance(receiver, ast.Call):
            return False
        found, value = self._resolve(function, dotted_path(receiver.func))
        return found and self._project_function(value) is not None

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
                f"tystio/viewer/manifest.py: agents: duplicate agent name {node.name}"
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
