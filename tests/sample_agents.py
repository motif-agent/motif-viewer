from collections.abc import Callable

from tystio.viewer import agent, model, step, tool

ROUTES: dict[str, Callable[[str], str]] = {}


class Client:
    def create(self, prompt: str) -> str:
        return prompt


client = Client()


@tool(description="문서를 찾는다")
def search_docs(query: str) -> list[str]:
    return [summarize(query)]


@tool
def calculator(expression: str) -> str:
    return expression


@model(name="claude")
def ask_llm(prompt: str) -> str:
    return client.create(prompt)


@step
def summarize(text: str) -> str:
    return ask_llm(text)


def build_prompt(question: str) -> str:
    return f"{question}\n{search_docs(question)}"


@step
async def draft(question: str) -> str:
    prompt = build_prompt(question)
    return ask_llm(prompt)


@step
def fallback(question: str) -> str:
    return question


def run_with(tools: list[Callable[[str], object]], question: str) -> str:
    return question


@agent(description="질문에 답한다")
async def rag(question: str) -> str:
    if not question:
        return fallback(question)
    answer = await draft(question)
    handler = ROUTES.get(question)
    if handler is not None:
        handler(question)
    ROUTES[question](answer)
    run_with([calculator], question)
    return answer


class Planner:
    @step
    def plan(self, goal: str) -> str:
        return self.refine(goal)

    @step
    def refine(self, goal: str) -> str:
        return goal

    @staticmethod
    def label(goal: str) -> str:
        return goal


@agent
def planner(goal: str) -> str:
    return Planner().plan(goal)


def ping(depth: int) -> int:
    return pong(depth - 1) if depth else 0


def pong(depth: int) -> int:
    return ping(depth)


def plain_agent(question: str) -> str:
    ping(3)
    return summarize(question)
