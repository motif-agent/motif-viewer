import ast
import builtins
import inspect
import textwrap
from collections.abc import Iterable, Iterator
from enum import StrEnum
from pathlib import Path
from typing import Any

__all__ = [
    "Certainty",
    "FunctionNode",
    "conditional_calls",
    "definition_of",
    "display_path",
    "dotted_path",
    "find_function",
    "first_line_of",
    "interface_of",
    "is_local",
    "resolve",
]

FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef
NESTED_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


class Certainty(StrEnum):
    CONFIRMED = "confirmed"
    POSSIBLE = "possible"
    UNRESOLVED = "unresolved"


CERTAINTY_RANK = {Certainty.UNRESOLVED: 0, Certainty.POSSIBLE: 1, Certainty.CONFIRMED: 2}


def dotted_path(node: ast.expr) -> tuple[str, ...]:
    if isinstance(node, ast.Name):
        return (node.id,)
    if isinstance(node, ast.Attribute):
        owner = dotted_path(node.value)
        return (*owner, node.attr) if owner else ()
    return ()


def may_leave_early(statement: ast.stmt) -> bool:
    pending: list[ast.AST] = [statement]
    while pending:
        node = pending.pop()
        if isinstance(node, ast.Return | ast.Raise):
            return True
        pending.extend(
            child for child in ast.iter_child_nodes(node) if not isinstance(child, NESTED_SCOPES)
        )
    return False


def conditional_calls(
    statements: list[ast.stmt], conditional: bool = False
) -> Iterator[tuple[ast.Call, bool]]:
    for statement in statements:
        yield from _calls_in(statement, conditional)
        if may_leave_early(statement):
            conditional = True


def _calls_in_each(nodes: Iterable[ast.AST], conditional: bool) -> Iterator[tuple[ast.Call, bool]]:
    for node in nodes:
        yield from _calls_in(node, conditional)


def _calls_in(node: ast.AST, conditional: bool) -> Iterator[tuple[ast.Call, bool]]:
    if isinstance(node, ast.If | ast.While):
        yield from _calls_in(node.test, conditional)
        yield from conditional_calls(node.body, True)
        yield from conditional_calls(node.orelse, True)
    elif isinstance(node, ast.For | ast.AsyncFor):
        yield from _calls_in(node.iter, conditional)
        yield from conditional_calls(node.body, True)
        yield from conditional_calls(node.orelse, True)
    elif isinstance(node, ast.Try | ast.TryStar):
        yield from conditional_calls(node.body, True)
        yield from _calls_in_each(node.handlers, True)
        yield from conditional_calls(node.orelse, True)
        yield from conditional_calls(node.finalbody, conditional)
    elif isinstance(node, ast.With | ast.AsyncWith):
        yield from _calls_in_each(node.items, conditional)
        yield from conditional_calls(node.body, conditional)
    elif isinstance(node, ast.Match):
        yield from _calls_in(node.subject, conditional)
        yield from _calls_in_each(node.cases, True)
    elif isinstance(node, ast.IfExp):
        yield from _calls_in(node.test, conditional)
        yield from _calls_in_each([node.body, node.orelse], True)
    elif isinstance(node, ast.BoolOp):
        yield from _calls_in(node.values[0], conditional)
        yield from _calls_in_each(node.values[1:], True)
    elif isinstance(node, COMPREHENSIONS):
        first = node.generators[0]
        yield from _calls_in(first.iter, conditional)
        yield from _calls_in_each([first.target, *first.ifs, *node.generators[1:]], True)
        yield from _calls_in_each(
            [c for c in ast.iter_child_nodes(node) if not isinstance(c, ast.comprehension)],
            True,
        )
    elif isinstance(node, NESTED_SCOPES):
        yield from _calls_in_each(ast.iter_child_nodes(node), True)
    else:
        if isinstance(node, ast.Call):
            yield node, conditional
        yield from _calls_in_each(ast.iter_child_nodes(node), conditional)


def first_line_of(node: FunctionNode) -> int:
    return min([decorator.lineno for decorator in node.decorator_list] + [node.lineno])


def find_function(tree: ast.Module, name: str, first_line: int | None) -> FunctionNode | None:
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) or node.name != name:
            continue
        if first_line is None or first_line_of(node) == first_line:
            return node
    return None


def namespace_of(function: Any) -> dict[str, Any]:
    names: dict[str, Any] = dict(vars(builtins))
    names.update(getattr(function, "__globals__", {}))
    code = getattr(function, "__code__", None)
    free_names = () if code is None else code.co_freevars
    for name, cell in zip(free_names, getattr(function, "__closure__", None) or (), strict=False):
        try:
            names[name] = cell.cell_contents
        except ValueError:
            continue
    return names


def is_local(function: Any, name: str) -> bool:
    code = getattr(function, "__code__", None)
    return code is not None and (name in code.co_varnames or name in code.co_cellvars)


def resolve_attributes(value: object, attributes: Iterable[str]) -> tuple[bool, object]:
    for attribute in attributes:
        try:
            value = inspect.getattr_static(value, attribute)
        except AttributeError:
            return False, None
        if isinstance(value, staticmethod | classmethod):
            value = value.__func__
    return True, value


def resolve(function: Any, path: tuple[str, ...]) -> tuple[bool, object]:
    if not path or is_local(function, path[0]):
        return False, None
    namespace = namespace_of(function)
    if path[0] not in namespace:
        return False, None
    return resolve_attributes(namespace[path[0]], path[1:])


def display_path(file: str, root: Path | None = None) -> str:
    path = Path(file)
    try:
        return path.resolve().relative_to((root or Path.cwd()).resolve()).as_posix()
    except (ValueError, OSError):
        return path.as_posix()


def _parameter(argument: ast.arg, kind: str, default: ast.expr | None) -> dict[str, Any]:
    return {
        "name": argument.arg,
        "kind": kind,
        "annotation": None if argument.annotation is None else ast.unparse(argument.annotation),
        "default": None if default is None else ast.unparse(default),
    }


def _parameters(arguments: ast.arguments) -> list[dict[str, Any]]:
    positional = [*arguments.posonlyargs, *arguments.args]
    defaults: list[ast.expr | None] = [None] * (len(positional) - len(arguments.defaults))
    defaults += arguments.defaults
    records = [
        _parameter(
            argument,
            "positional_only" if index < len(arguments.posonlyargs) else "positional",
            default,
        )
        for index, (argument, default) in enumerate(zip(positional, defaults, strict=True))
    ]
    if arguments.vararg is not None:
        records.append(_parameter(arguments.vararg, "variadic_positional", None))
    records += [
        _parameter(argument, "keyword_only", default)
        for argument, default in zip(arguments.kwonlyargs, arguments.kw_defaults, strict=True)
    ]
    if arguments.kwarg is not None:
        records.append(_parameter(arguments.kwarg, "variadic_keyword", None))
    return records


def definition_of(value: Any) -> tuple[ast.Module, str, int] | None:
    target = inspect.unwrap(value.__func__ if inspect.ismethod(value) else value)
    try:
        lines, first_line = inspect.getsourcelines(target)
        file = inspect.getsourcefile(target) or "?"
        tree = ast.parse(textwrap.dedent("".join(lines)))
    except (OSError, TypeError, SyntaxError):
        return None
    return tree, file, first_line


def interface_of(value: Any) -> dict[str, Any] | None:
    found = definition_of(value)
    if found is None:
        return None
    tree = found[0]
    definition = tree.body[0] if tree.body else None
    if not isinstance(definition, FunctionNode):
        return None
    return interface_of_definition(definition)


def interface_of_definition(definition: FunctionNode) -> dict[str, Any]:
    returns = None if definition.returns is None else ast.unparse(definition.returns)
    text = f"({ast.unparse(definition.args)})" + ("" if returns is None else f" -> {returns}")
    return {"text": text, "parameters": _parameters(definition.args), "returns": returns}
