import inspect

from tystio.viewer import NodeKind, NodeMark, agent, mark_of, model, step, tool


def test_a_bare_mark_returns_the_same_function_and_records_its_kind() -> None:
    def answer(question: str) -> str:
        return question.upper()

    marked = step(answer)
    assert marked is answer
    assert marked("hi") == "HI"
    assert mark_of(marked) == NodeMark(NodeKind.STEP)


def test_a_mark_with_keywords_records_the_name_and_description() -> None:
    @tool(name="search", description="문서를 찾는다")
    def search_docs(query: str) -> str:
        return query

    assert search_docs("q") == "q"
    assert mark_of(search_docs) == NodeMark(NodeKind.TOOL, "search", "문서를 찾는다")


async def test_marking_keeps_a_coroutine_function_a_coroutine_function() -> None:
    @agent
    async def rag(question: str) -> str:
        return question

    assert inspect.iscoroutinefunction(rag)
    assert await rag("q") == "q"
    assert mark_of(rag) == NodeMark(NodeKind.AGENT)


def test_marks_follow_bound_methods_to_their_function() -> None:
    class Holder:
        @model
        def call(self, prompt: str) -> str:
            return prompt

    assert mark_of(Holder().call) == NodeMark(NodeKind.MODEL)


def test_values_without_a_mark_or_with_a_failing_attribute_have_no_mark() -> None:
    class Exploding:
        def __getattr__(self, name: str) -> object:
            raise RuntimeError(name)

    assert mark_of(len) is None
    assert mark_of(Exploding()) is None
