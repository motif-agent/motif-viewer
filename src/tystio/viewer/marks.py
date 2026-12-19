import functools
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, overload

MARK_ATTRIBUTE = "__tystio_viewer_mark__"


class NodeKind(StrEnum):
    AGENT = "agent"
    STEP = "step"
    TOOL = "tool"
    MODEL = "model"
    FUNCTION = "function"


FOLLOWED_KINDS = frozenset({NodeKind.AGENT, NodeKind.STEP, NodeKind.FUNCTION})


@dataclass(frozen=True)
class NodeMark:
    kind: NodeKind
    name: str | None = None
    description: str | None = None


class Marker:
    def __init__(self, kind: NodeKind) -> None:
        self.kind = kind

    @overload
    def __call__[F: Callable[..., Any]](self, target: F, /) -> F: ...

    @overload
    def __call__[F: Callable[..., Any]](
        self,
        target: None = None,
        /,
        *,
        name: str | None = None,
        description: str | None = None,
    ) -> Callable[[F], F]: ...

    def __call__(
        self,
        target: Callable[..., Any] | None = None,
        /,
        *,
        name: str | None = None,
        description: str | None = None,
    ) -> Any:
        if target is None:
            return functools.partial(self._mark, name=name, description=description)
        return self._mark(target, name=None, description=None)

    def _mark(self, target: Any, *, name: str | None, description: str | None) -> Any:
        setattr(target, MARK_ATTRIBUTE, NodeMark(self.kind, name, description))
        return target


agent = Marker(NodeKind.AGENT)
step = Marker(NodeKind.STEP)
tool = Marker(NodeKind.TOOL)
model = Marker(NodeKind.MODEL)


def mark_of(value: object) -> NodeMark | None:
    try:
        mark = getattr(value, MARK_ATTRIBUTE, None)
    except Exception:
        return None
    return mark if isinstance(mark, NodeMark) else None
