<p align="right"><a href="https://github.com/motif-agent/motif-viewer/blob/main/README.md">English</a> · <b>한국어</b></p>

<div align="center">

<img src="https://raw.githubusercontent.com/motif-agent/motif-viewer/main/.github/assets/banner.svg" alt="tystio viewer: See the shape of your agent. 일반 Python 함수에 데코레이터를 붙이면 브라우저에서 호출 그래프를 보여 줍니다." width="100%">

<br>
<br>

<p>
일반 Python으로 작성한 에이전트 코드를 탐색 가능한 호출 그래프로 보여 주는, 의존성 없는 뷰어입니다.<br>
함수에 <code>@agent</code>, <code>@step</code>, <code>@tool</code>, <code>@model</code>을 붙이면 끝입니다. 그 밖에는 아무것도 바뀌지 않습니다.
</p>

<p>
<a href="https://github.com/motif-agent/motif-viewer/actions/workflows/ci.yml"><img src="https://github.com/motif-agent/motif-viewer/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
<a href="https://pypi.org/project/tystio-viewer/"><img src="https://img.shields.io/pypi/v/tystio-viewer?style=flat-square&label=pypi&labelColor=0A0C10&color=3DDC97" alt="PyPI 버전"></a>
<a href="https://pypi.org/project/tystio-viewer/"><img src="https://img.shields.io/pypi/pyversions/tystio-viewer?style=flat-square&label=python&labelColor=0A0C10&color=3DDC97" alt="Python 버전"></a>
<a href="#의존성-0개"><img src="https://img.shields.io/badge/dependencies-0-3DDC97?style=flat-square&labelColor=0A0C10" alt="의존성 0개"></a>
<a href="https://pypi.org/project/tystio-viewer/"><img src="https://img.shields.io/badge/platform-OS%20independent-3DDC97?style=flat-square&labelColor=0A0C10" alt="플랫폼: OS 무관"></a>
<a href="https://github.com/motif-agent/motif-viewer/blob/main/LICENSE"><img src="https://img.shields.io/pypi/l/tystio-viewer?style=flat-square&label=license&labelColor=0A0C10&color=3DDC97" alt="라이선스"></a>
</p>

<p>
<a href="#빠른-시작"><b>빠른 시작</b></a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="#미리-보기"><b>데모</b></a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="#사용법"><b>사용법</b></a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="https://motif-agent.github.io/motif-agent"><b>문서</b></a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="#레퍼런스"><b>레퍼런스</b></a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="https://github.com/motif-agent/motif-agent"><b>tystio-agent</b></a>
</p>

</div>

<br>

## 미리 보기

<div align="center">
<img src="https://raw.githubusercontent.com/motif-agent/motif-viewer/main/.github/assets/demo.gif" alt="다크 모드의 tystio viewer 화면: 확정·가능·미해결 간선이 있는 작은 고객 지원 에이전트의 호출 그래프, 이어서 스텝, 미해결 디스패치 대상, 도구의 상세 패널과 아래쪽 진단 목록." width="100%">
<br>
<sub>작은 고객 지원 에이전트를 내장 뷰어로 연 화면입니다.</sub>
</div>

<br>

## 왜 tystio viewer인가

에이전트 코드는 옆으로 자랍니다. 진입 함수 하나가 여러 도우미 함수로 갈라지고, 모델 호출은 라우터 뒤에 숨고, 도구는 실행 중에 딕셔너리에서 골라집니다. 소스를 읽어도 전체 모양이 보이지 않고, 손으로 그린 다이어그램은 다음 커밋에서 낡습니다.

tystio viewer는 그 모양을 코드에서 직접 그립니다.

- **에이전트를 쓰는 방식을 바꾸지 않습니다.** 데코레이터는 작은 표시만 붙이고 같은 함수를 그대로 돌려줍니다. 호출 방식, 시그니처, 반환값은 그대로입니다.
- **에이전트를 실행하지 않습니다.** 함수가 존재하도록 모듈을 import할 뿐, 어떤 함수도 호출하지 않습니다. 그래프는 `ast`로 소스를 읽어 만들므로 API 키도, 네트워크도, 시험 입력도 필요 없습니다. tystio-agent 같은 런타임이 같은 페이지에 실행 경로를 붙여 띄울 수 있지만, 그때 실행은 뷰어가 아니라 그 런타임에서 일어납니다.
- **확실하지 않은 것은 확실하지 않다고 말합니다.** 모든 간선은 `confirmed`, `possible`, `unresolved` 중 하나이고, 정적으로 풀 수 없는 호출은 조용히 빠지지 않고 진단으로 남습니다.
- **아래에 깔린 것이 없는 패키지 하나입니다.** 의존성은 표준 라이브러리뿐이고, 뷰어는 wheel 안에 든 HTML 파일 하나입니다.

<br>

## 기능

<table>
<tr>
<td width="50%" valign="top">

**프레임워크가 아니라 표시**<br>
<sub>`@agent`, `@step`, `@tool`, `@model`은 그대로 쓰거나 `name=`, `description=`과 함께 씁니다. 지워도 코드 동작은 똑같습니다.</sub>

</td>
<td width="50%" valign="top">

**부작용 없는 정적 분석**<br>
<sub>호출 대상을 클로저, 모듈 전역, 내장 이름, 점 경로, `self.method()`, `Planner().plan()`, 그리고 `self.client = Client()`나 `client: Client`처럼 코드가 클래스를 밝힌 객체에서 찾습니다. 따라가지 못한 호출은 버리지 않고 알려 줍니다. 에이전트의 어떤 코드도 실행하지 않습니다.</sub>

</td>
</tr>
<tr>
<td valign="top">

**불확실성을 드러내는 간선**<br>
<sub>본문 최상위 호출은 `confirmed`, 분기·반복·`try`·컴프리헨션 안이나 이른 `return` 뒤의 호출은 `possible`, 동적 디스패치는 `unresolved`이며 진단으로 보고합니다.</sub>

</td>
<td valign="top">

**코딩 중 실시간 갱신**<br>
<sub>`tystio-viewer dev`는 로컬에서 그래프를 띄우고, 작업 디렉터리의 `.py` 파일이 바뀔 때마다 별도 프로세스에서 다시 만듭니다.</sub>

</td>
</tr>
<tr>
<td valign="top">

**페이지에서 에이전트 실행해 보기**<br>
<sub>런타임이 실행 경로와 함께 페이지를 띄우면, 에이전트 상세 패널에 JSON 입력란이 생기고 실행마다 결과·출력·진단·`run_id`·`trace_id`가 표시됩니다. 실행 기록은 뷰어가 아니라 런타임과 그 OpenTelemetry 브리지가 남깁니다.</sub>

</td>
<td valign="top">

**정적 파일로 공유**<br>
<sub>`tystio-viewer page`는 뷰어와 매니페스트를 한 폴더에 써서 어떤 정적 파일 서버로도 열 수 있게 합니다.</sub>

</td>
</tr>
<tr>
<td valign="top">

<a id="의존성-0개"></a>**의존성 0개**<br>
<sub>`dependencies = []`이며 시험이 이를 고정합니다. 뷰어 페이지는 엄격한 Content Security Policy 아래에서 외부 요청 없이 동작합니다.</sub>

</td>
<td valign="top">

**열린 매니페스트 계약**<br>
<sub>그래프는 검증기가 딸린 버전 있는 JSON 문서(`schema_version: "1"`)입니다. 이 형식을 내보내는 도구라면 무엇이든 이 뷰어를 쓸 수 있습니다.</sub>

</td>
</tr>
</table>

<br>

## 빠른 시작

Python 3.12 이상이 필요합니다.

```bash
pip install tystio-viewer
```

다음 코드를 `my_agent.py`로 저장합니다.

```python
from tystio.viewer import agent, model, step, tool


@tool
def search(query: str) -> list[str]: ...


@model(name="claude-sonnet")
def llm(prompt: str) -> str: ...


@step
def draft(question: str) -> str:
    return llm(f"{question} {search(question)}")


@agent(description="질문에 답한다")
def rag(question: str) -> str:
    return draft(question)
```

같은 디렉터리에서 뷰어를 띄웁니다.

```bash
tystio-viewer dev my_agent:rag
```

```text
Agent graph: http://127.0.0.1:8000/index.html?manifest=manifest.json&watch=1
The graph redraws when you save a file. Press Ctrl+C to stop.
```

출력된 주소를 엽니다. `my_agent.py`를 고쳐 저장하면 그래프가 다시 그려집니다.

> [!TIP]
> 설치 없이 써 보려면 `uvx tystio-viewer dev my_agent:rag`로 일회용 환경에서 같은 명령을 실행할 수 있습니다.

<br>

## 사용법

### 매니페스트 내보내기

CI, 코드 리뷰, 다른 도구에서 쓰도록 그래프를 JSON으로 씁니다.

```bash
tystio-viewer manifest my_agent:rag -o manifest.json
```

표시한 함수는 노드가 되고, 호출은 확실성이 붙은 간선이 됩니다.

```json
{
  "id": "my_agent.rag",
  "kind": "agent",
  "name": "rag",
  "description": "질문에 답한다",
  "location": { "file": "my_agent.py", "line": 17 },
  "interface": { "text": "(question: str) -> str", "...": "..." }
}
```

```json
{ "from": "my_agent.rag", "to": "my_agent.draft", "certainty": "confirmed" }
```

참조를 여러 개 넘기거나 에이전트 리스트·튜플을 넘기면 매니페스트 하나에 함께 담깁니다. 예: `tystio-viewer manifest app:agents other:helper`.

### 표시를 붙이기 전에 기존 코드 보기

표시가 없는 코드에도 구조는 있습니다. `--all-functions`를 붙이면 에이전트가 닿는 프로젝트 함수가 모두 `function` 노드가 되므로, 어떤 프레임워크로 작성한 에이전트든 데코레이터를 하나도 붙이지 않고 그래프를 볼 수 있습니다.

```bash
tystio-viewer dev my_agent:rag --all-functions
```

표시된 함수는 원래 종류를 유지합니다. 작업 디렉터리 밖이나 `site-packages` 안의 함수는 플래그가 없을 때와 같이 숨깁니다.

에이전트 프레임워크로 이미 선언한 도구는 플래그와 관계없이 `tool` 노드로 인식합니다.

| 프레임워크 | 데코레이터 |
|---|---|
| LangChain | `langchain_core`의 `@tool` |
| OpenAI Agents SDK | `@function_tool` |
| MCP Python SDK | `@server.tool()` |
| PydanticAI | `@agent.tool`, `@agent.tool_plain` |
| CrewAI | `@tool("이름")` |

데코레이터는 실제로 가리키는 패키지와 이름으로 판별하므로, import 별칭을 써도 인식하고 직접 만든 `@tool`은 인식하지 않습니다. 도구 객체의 메서드 호출(`search.invoke(...)` 등)도 그 도구로 이어지며, docstring 첫 줄이 설명이 됩니다.

프레임워크의 에이전트 객체도 다룹니다. OpenAI Agents SDK의 `Agent`, CrewAI의 `Agent`·`Crew`, PydanticAI의 `Agent`가 대상입니다. 진입점으로 지정하거나 함수 안에서 호출하면, 그 객체의 도구·handoff·크루 구성원이 `possible` 간선으로 나타납니다. 이 가운데 무엇을 쓸지는 실행할 때 모델이 정하기 때문입니다.

```bash
tystio-viewer dev my_agent:triage
```

```python
triage = Agent(name="triage", handoffs=[weather_agent])


async def answer(question: str) -> str:
    return await Runner.run(triage, question)
```

`my_agent:triage`와 `my_agent:answer` 어느 쪽을 주어도 `triage`, `weather_agent`, 그 도구까지 그립니다. 에이전트 객체는 id와 위치를 얻을 수 있도록 프로젝트 모듈의 이름에 대입되어 있어야 합니다.

LangGraph 그래프도 컴파일 여부와 관계없이 에이전트로 다룹니다. 그래프의 노드는 그래프에서 붙인 이름의 스텝이 되고, 그래프의 간선으로 이어집니다. 일반 간선은 `confirmed`, 조건부 간선과 `Command` 목적지는 `possible`입니다. 각 노드 안의 코드도 평소처럼 따라가므로, 노드가 부르는 도구와 모델이 그 아래에 나타납니다. `ToolNode`는 자기 도구로 이어지고, 하위 그래프는 자기 노드를 가진 에이전트로 그립니다.

```python
builder = StateGraph(State)
builder.add_node("plan", plan)
builder.add_node("tools", ToolNode([search]))
builder.add_edge(START, "plan")
builder.add_conditional_edges("plan", route, {"tools": "tools", END: END})
graph = builder.compile()
```

`tystio-viewer dev my_graph:graph`는 `graph → plan`, `plan → tools`, `tools → search`를 그립니다. 경로 맵도, 함수 반환 타입의 `Literal` 주석도 없어 목적지를 알 수 없는 조건부 간선은 `unresolved`로 그리고 진단으로 알립니다.

모듈을 import하다 실패하면(예: import 시점에 환경 변수에서 API 키를 읽는 경우) 오류 메시지가 원인을 알려 줍니다(`loading raised KeyError: 'OPENAI_API_KEY'`). 실제로 호출하는 것은 없으므로 임시 값만 넣어도 됩니다.

### PR에서 구조 변경 리뷰

`diff`는 두 매니페스트를 비교합니다. 어떤 노드·간선·진단이 추가되거나 사라지거나 바뀌었는지, 그리고 각 에이전트가 새로 닿게 되거나 더는 닿지 않는 도구와 모델이 무엇인지 알려 줍니다.

```bash
tystio-viewer diff before.json after.json
```

```text
Summary: nodes +2 -0, edges +2 -0
+ agent my_agent.billing
+ tool my_agent.refund
+ my_agent.billing -> my_agent.refund (confirmed)
+ my_agent.order_status -> my_agent.refund (confirmed)
+ agent support can now reach my_agent.refund
```

`--format markdown`은 표와 Mermaid 그래프가 담긴 PR 코멘트를 씁니다. GitHub가 그래프를 그려 주며, 추가된 노드는 초록, 사라진 노드는 빨강으로 표시됩니다. `--exit-code`를 주면 구조가 바뀌었을 때 `1`로 끝납니다.

이 저장소의 GitHub Action은 PR마다 이 일을 합니다. 기준 커밋과 PR에서 각각 매니페스트를 만들고, 보고서를 job summary에 쓰고, PR 코멘트 하나를 최신 상태로 유지합니다.

```yaml
name: agent structure
on: pull_request
permissions:
  contents: read
  pull-requests: write
jobs:
  structure:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v6
        with:
          python-version: "3.12"
      - run: pip install -r requirements.txt
      - uses: motif-agent/motif-viewer@main
        with:
          agents: my_agent:rag my_agent:triage
```

이 단계에는 에이전트를 import할 수 있는 Python이 필요하므로 의존성을 먼저 설치합니다. tystio-viewer는 표준 라이브러리만으로 action 소스에서 바로 실행되므로 따로 설치하지 않습니다. 입력은 `agents`(필수, 공백으로 구분한 참조), `working-directory`, `all-functions`, `comment`(`"false"`면 job summary에만 남김), `python`, `github-token`입니다. 출력은 `changed`입니다. 코멘트는 구조가 바뀌었을 때만 달리고, 이후 푸시에서는 같은 코멘트를 고칩니다. 포크에서 온 PR은 읽기 전용 토큰을 받으므로 보고서는 job summary에만 남습니다. `@main`은 검토한 커밋으로 고정해 쓰세요.

### Markdown에 그래프 그리기

```bash
tystio-viewer manifest my_agent:rag --format mermaid
```

출력은 Mermaid `flowchart`입니다. ` ```mermaid ` 블록에 넣으면 GitHub가 그려 주므로 README나 설계 문서에 그래프를 둘 수 있습니다.

### 깊은 그래프 읽기

그래프는 진입점 에이전트에서 아래로 흐릅니다. 호출은 모두 아래를 향하고, 순환을 닫는 호출만 위로 올라가 호출한 쪽으로 들어가며, 자기 자신을 부르는 함수는 오른쪽에 고리로 표시됩니다. 간선은 모서리가 둥근 직선으로, 두 줄 사이에서 저마다 다른 높이로 꺾여 서로 겹치지 않고 직각으로만 엇갈립니다. 서로 이어지지 않은 묶음은 나란히 놓입니다. 노드 왼쪽 위의 색 타일 아이콘이 종류를 알려 줍니다. 에이전트는 로봇, 스텝은 화살표, 함수는 ƒ, 도구는 렌치, 모델은 반짝임, 검증기는 방패, 슬롯은 교체 화살표, release gate는 자물쇠, 미해결 대상은 물음표입니다. 셋째 줄은 역할을, 역할이 없으면 파일과 줄을 보여 줍니다. 오른쪽 아래의 둥근 배지는 진입점, 순환에 포함된 노드, 호출하는 곳이 둘 이상일 때의 호출 수, 오류와 경고 수, 미해결 호출 수, 권한이나 요구사항 선언을 표시합니다. 범례는 그래프에 쓰인 아이콘과 배지만 설명하고, 배지의 뜻은 노드의 툴팁과 접근성 이름에도 들어갑니다. 노드를 고르면 그 노드의 간선이 강조되고 나머지는 흐려집니다. "Fit"은 넓은 그래프를 패널 너비로 줄입니다.

노드에 포인터나 키보드 초점이 있을 때 보이는 `−` 버튼은 그 노드가 부르는 것을 접고, 접힌 노드에는 숨긴 노드 수(`+5`)가 표시됩니다. 보이는 다른 노드도 부르는 노드는 그대로 남습니다. 노드 상세의 "Focus here"는 그 노드와 그 노드가 부르는 것만 그리고, 그래프 위에 에이전트부터의 경로를 보여 줍니다. "Show all"로 돌아갑니다. 진단 목록 등에서 숨겨진 노드를 고르면 접기가 풀립니다. `dev`가 다시 그려도 보기 상태는 유지됩니다.

### 정적 뷰어 배포

뷰어를 매니페스트와 함께 묶습니다.

```bash
tystio-viewer page -o viewer --manifest manifest.json
```

```text
Wrote the viewer to viewer.
Page: index.html?manifest=manifest.json
Local server: python -m http.server --bind 127.0.0.1 --directory viewer 8000
Browser: http://localhost:8000/index.html?manifest=manifest.json
```

페이지를 연 뒤 매니페스트 파일을 끌어다 놓아도 됩니다.

### Python에서 매니페스트 만들기

```python
from tystio.viewer import build_manifest
from tystio.viewer.schema import validate_manifest

from my_agent import rag

manifest = build_manifest([rag], version="2026.11")
validate_manifest(manifest)
```

문서가 schema v1과 맞지 않으면 `validate_manifest`가 `ManifestError`를 올립니다. 다른 도구가 만든 매니페스트도 같은 검사로 지킬 수 있습니다.

### tystio-agent와 함께

[tystio-agent](https://github.com/motif-agent/motif-agent)는 모델·도구 호출을 중재하고 정책 검증을 통과한 결과만 내보내는 런타임입니다. tystio-viewer에 의존하며, 이 뷰어가 읽을 매니페스트를 스스로 만듭니다. 실행이 실제로 무엇을 했는지는 이 뷰어가 그리지 않습니다. tystio-agent가 감사 로그에 남기고, OpenTelemetry 브리지를 통해 span으로도 남기므로 추적 백엔드에서 `trace_id`로 엽니다. 페이지에 실행 버튼을 두려는 런타임은 `tystio.viewer.server`의 `RunCommand`로 실행 경로를 붙입니다(아래 참조의 실행 경로 항목). 런타임, 감사 로그, 이 뷰어를 쓰는 방법은 [tystio 개발자 문서](https://motif-agent.github.io/motif-agent)에 있습니다.

<br>

## 아키텍처

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/assets/architecture-dark.svg">
  <img src="https://raw.githubusercontent.com/motif-agent/motif-viewer/main/.github/assets/architecture.svg" alt="아키텍처: 데코레이터를 붙인 Python 함수를 정적 분석(marks.py, analysis.py, manifest.py, schema.py)이 읽어 schema v1 manifest.json을 만들고, 단일 파일 뷰어가 이를 그립니다. CLI는 manifest, dev, page 세 가지 방법으로 엽니다." width="100%">
</picture>

| 모듈 | 역할 |
|---|---|
| `marks.py` | 데코레이터 네 개와 `mark_of`. 표시는 함수의 속성 하나에 담깁니다. |
| `analysis.py` | 호출 대상을 찾고 호출이 조건부인지 판단합니다. |
| `manifest.py` | 각 진입 함수에서 `agent`·`step` 본문을 따라가며 노드, 간선, 진단을 만듭니다. |
| `schema.py` | schema v1 상수, 필드 기본값, `validate_manifest`를 소유합니다. |
| `loader.py` | `module:attribute` 참조를 현재 디렉터리에서도 찾아 import합니다. |
| `server.py` | 로컬 서버: 페이지, 파일이 바뀌면 하위 프로세스로 다시 만드는 매니페스트, 요청을 명령에 넘기는 선택적 `/run` 경로, `Host`·`Origin`·토큰 검사, 다른 페이지가 뷰어를 프레임에 넣지 못하게 하는 헤더. |
| `mermaid.py` | 매니페스트를 Mermaid flowchart로 씁니다. |
| `diff.py` | 두 매니페스트를 비교해 텍스트나 Markdown으로 알립니다. |
| `cli.py` | `manifest`, `dev`, `page`, `diff` 명령. |
| `action.yml`, `action/structure_diff.sh` | PR의 구조 변경을 알리는 GitHub Action. |
| `index.html` | 접기·초점 보기를 지원하는 그래프, 상세, 진단, 그리고 실행 경로가 있을 때의 실행 패널을 담은 단일 파일 뷰어. |

<br>

## 비교

에이전트 구조를 이해하는 다른 방법과 tystio viewer의 관계입니다. 특정 제품이 아니라 접근 방식의 비교이며, 각각 쓰임새가 있습니다.

| | 손으로 그린 다이어그램 | 프레임워크 그래프 내보내기 | 런타임 추적 | **tystio viewer** |
|---|:---:|:---:|:---:|:---:|
| 일반 Python 함수에 쓸 수 있음 | 예 | 해당 프레임워크 그래프만 | 대개 가능, 계측 필요 | **예** |
| 에이전트를 실행해야 함 | 아니요 | 대개 아니요 | 예 | **아니요** |
| 코드와 동기화됨 | 아니요 | 예 | 예 | **예** |
| *일어날 수 있는* 호출 표시 | 그렸다면 | 선언된 간선만 | 아니요 | **예, `possible`로** |
| *실제로 일어난* 호출 표시 | 아니요 | 아니요 | 예 | **아니요, 추적 도구로** |
| 추가 의존성·서비스 | 없음 | 해당 프레임워크 | SDK, 흔히 백엔드 | **없음** |

tystio viewer는 정적 지도입니다. 추적 도구를 대신하지 않고 보완합니다. 코드가 무엇을 할 수 있는지는 tystio viewer로, 한 번의 실행이 실제로 무엇을 했는지는 OpenTelemetry 백엔드 같은 추적 도구로 봅니다.

<br>

## 로드맵

**아직 배포 전**

- [x] `manifest --format mermaid`로 그래프를 Mermaid flowchart로 씁니다
- [x] `diff`가 두 매니페스트를 텍스트나 Markdown으로 비교하며 `--exit-code`를 지원합니다
- [x] GitHub Action이 PR마다 구조 변경을 코멘트 하나로 알립니다
- [x] 코드가 클래스를 밝힌 객체의 메서드 호출을 따라갑니다: 클래스 호출로 만들거나 클래스로 주석한 지역 변수, `__init__`에서 한 번 대입한 속성
- [x] 따라가지 못한 호출을 알리고(`untracked_call`), `getattr(o, name)()`·`TOOLS.get(name)()`처럼 호출 결과를 다시 호출하면 `unresolved`로 그립니다
- [x] LangGraph 그래프를 진입점으로 쓸 수 있습니다: 노드는 스텝, 그래프 간선을 그대로 그리고, `ToolNode`는 도구로 이어집니다
- [x] 뷰어에서 노드의 버튼으로 그 노드가 부르는 것을 접고, 상세 패널에서 그 노드가 닿는 곳만 보며, 그래프 위에 에이전트부터의 경로를 표시합니다
- [x] 뷰어가 교차를 줄인 계층 배치로 그래프를 그리고, 노드의 종류를 아이콘으로, 상태를 배지로 표시하며, 고른 노드의 간선을 강조하고, 넓은 그래프를 패널 너비에 맞출 수 있습니다

**0.3.0에서 바뀜**

- [x] 프로젝트 이름을 motif-viewer에서 tystio-viewer로 바꿨습니다: `tystio-viewer`를 설치하고, `tystio.viewer`를 import하고, `tystio-viewer`를 실행합니다. 0.3.0이 `tystio-viewer`의 첫 릴리스이고, PyPI의 이전 릴리스는 `motif-viewer` 0.2.0입니다. 새 배포본이 이를 대체하지 않으므로 `python -m pip uninstall motif-viewer`로 지웁니다. 저장소와 Action 참조는 `motif-agent/motif-viewer` 그대로입니다. 표시 속성은 `__tystio_viewer_mark__`, 실행 토큰 헤더는 `X-Tystio-Run-Token`이고 Action의 변수는 `TYSTIO_`로 시작합니다. 0.2가 쓴 매니페스트는 그대로 읽고 비교합니다
- [x] `--all-functions`: 표시 없는 프로젝트 함수를 `function` 노드로 그려, 데코레이터를 붙이기 전에도 기존 코드의 그래프를 볼 수 있습니다
- [x] LangChain, OpenAI Agents SDK, MCP, PydanticAI, CrewAI 데코레이터로 선언한 도구를 `tool` 노드로 그립니다
- [x] OpenAI Agents SDK, CrewAI, PydanticAI의 에이전트 객체를 도구·handoff와 함께 진입점으로 쓸 수 있습니다
- [x] import 중에 실패한 모듈은 예외 종류와 메시지로 알립니다
- [x] 뷰어 화면, CLI 출력, 매니페스트 진단 메시지는 영어입니다

**0.2.0에서 바뀜**

- [x] 감사 로그 실행 오버레이와 `page --audit`를 없앴습니다. 실행은 추적 백엔드에서 봅니다
- [x] 매니페스트의 선택 필드 `agents[].inputs`와 실행 경로 계약(`validate_run_request`, `validate_run_response`)
- [x] `motif.viewer.server` 공개: `ManifestSource`는 생성 명령을 받고, `RunCommand`가 `/run`을 처리합니다

**0.1.0에 포함됨**

- [x] `@agent`, `@step`, `@tool`, `@model` 데코레이터와 `mark_of`
- [x] `confirmed` / `possible` / `unresolved` 간선과 진단을 내는 정적 호출 그래프 분석
- [x] `validate_manifest`가 딸린 매니페스트 schema v1
- [x] `manifest`, `dev`, `page` 명령
- [x] 노드 상세와 진단을 갖춘 단일 파일 뷰어
- [x] Trusted Publishing을 통한 PyPI 배포

0.3.0 이후의 공개 계획은 아직 없습니다. 아이디어와 요청은 [Issues](https://github.com/motif-agent/motif-viewer/issues)에서 다룹니다. 공개 이름을 바꿀 때는 이에 의존하는 tystio-agent와 버전을 함께 맞춥니다.

<br>

## 기여하기

오타 수정부터 분석 규칙까지 어떤 기여든 환영합니다. 이 프로젝트는 [uv](https://docs.astral.sh/uv/)를 씁니다.

```bash
git clone https://github.com/motif-agent/motif-viewer.git
cd motif-viewer
uv sync
make quality
```

`make quality`는 ruff 검사·서식, mypy strict, 분기 커버리지 90% 이상의 pytest를 차례로 실행합니다. CI는 모든 PR에서 Python 3.12·3.13·3.14로 같은 타깃을 실행합니다.

PR을 열기 전에 다음 규칙을 확인해 주세요.

- **표준 라이브러리만.** `[project] dependencies`는 비어 있어야 하며 `tests/test_dependencies.py`가 이를 고정합니다.
- **한 방향 의존.** `tystio.agent`는 `tystio.viewer`를 가져올 수 있지만 반대는 안 됩니다. 시험도 마찬가지입니다.
- **공용 네임스페이스.** `tystio`는 PEP 420 네임스페이스 패키지이므로 `src/tystio/__init__.py`를 두지 않습니다.
- **고정된 공개 표면.** 공개 이름은 각 모듈의 `__all__`이 정하며 `tests/test_public_surface.py`가 고정합니다.
- **주석 대신 이름.** 코드에는 주석과 docstring을 쓰지 않습니다. 오류 메시지는 `tystio/viewer/<module>.py: <대상>: <이유>` 형식입니다.

버그나 잘못 풀리는 분석 사례를 찾았다면 최소 코드 조각과 그 코드가 만든 매니페스트를 담아 [이슈를 열어](https://github.com/motif-agent/motif-viewer/issues/new) 주세요. 대개 그것만으로 시험 하나를 만들 수 있습니다.

참여하면 [행동 강령](https://github.com/motif-agent/motif-viewer/blob/main/CODE_OF_CONDUCT.md)을 따르는 것으로 봅니다. 보안 문제는 이슈가 아니라 [SECURITY.md](https://github.com/motif-agent/motif-viewer/blob/main/SECURITY.md)에 따라 비공개로 알려 주세요.

<br>

## 레퍼런스

<details>
<summary><b>CLI</b></summary>

<br>

```text
tystio-viewer manifest my_agent:rag [module:attribute ...] [-o manifest.json] [--format json|mermaid] [--version V] [--all-functions]
tystio-viewer dev my_agent:rag [--host 127.0.0.1] [--port 8000] [--allow-host HOST ...] [--version V] [--all-functions]
tystio-viewer page -o viewer_dir [--manifest manifest.json]
tystio-viewer diff old.json new.json [--format text|markdown] [-o report] [--exit-code]
```

`python -m tystio.viewer`로도 실행합니다. 설치 파일에는 뷰어 페이지(`index.html`)가 들어 있어 따로 받을 것이 없습니다. 뷰어 화면은 영어로 표시합니다.

- `module:attribute`는 에이전트 함수나 프레임워크 에이전트 객체 하나, 또는 그 리스트·튜플을 가리킵니다. 모듈은 현재 작업 디렉터리에서도 찾습니다(`tystio.viewer.loader.load_reference`). import 중에 난 예외는 `loading raised <종류>: <메시지>`로 알립니다. 성공은 `0`, 사용법 오류는 `2`, 실패는 `1`입니다.
- `manifest`는 매니페스트 JSON을 표준 출력이나 `-o` 파일에 씁니다. `--format mermaid`를 주면 Mermaid flowchart를 씁니다.
- `diff`는 두 매니페스트를 검증한 뒤 노드(종류, 이름, 설명, 인터페이스), 간선과 그 확실성, 진단, 각 에이전트가 닿는 도구와 모델을 비교합니다. 진단 메시지의 줄 번호는 무시하므로 코드를 옮기기만 한 것은 변경이 아닙니다. 한쪽 매니페스트에만 있는 에이전트는 추가되거나 사라진 노드로 나타납니다. `--format markdown` 출력은 `<!-- tystio-viewer:structure-diff -->`로 시작하므로 봇이 자기 코멘트를 다시 찾을 수 있습니다. 파일이 없으면 사용법 오류(`2`), 올바른 매니페스트가 아니면 실패(`1`)입니다.
- `--all-functions`(`manifest`·`dev`)를 주면 분석이 닿는 표시 없는 프로젝트 함수를 지나쳐 가지 않고 `function` 노드로 그립니다.
- `dev`는 로컬 서버를 띄우고 `http://<host>:<port>/index.html?manifest=manifest.json&watch=1` 주소를 출력합니다. `/index.html`(뷰어)과 `/manifest.json` 말고는 404이며, `dev`에는 실행 경로가 없습니다. `/manifest.json`을 요청할 때마다 현재 작업 디렉터리의 `.py` 파일 수정 시각과 크기를 보고, 바뀌었으면 별도 프로세스로 매니페스트를 다시 만듭니다. DNS 리바인딩을 막으려고 허용하지 않은 `Host` 헤더는 403으로 거절하며, `--host`가 loopback이 아니면 stderr에 경고를 냅니다.
- `page`는 이미 만든 매니페스트 JSON(예: 본체 패키지의 매니페스트 명령 출력)을 보는 정적 페이지를 만듭니다. 디렉터리에 `index.html`을 쓰고 매니페스트를 그 옆에 복사한 뒤, 열 주소와 `python -m http.server --bind 127.0.0.1` 명령을 출력합니다. 입력 파일이 없거나 이름이 겹치거나 출력 위치가 심볼릭 링크면 아무것도 쓰지 않고 사용법 오류(`2`)입니다.

</details>

<details>
<summary><b>데코레이터</b></summary>

<br>

- `agent`·`step`·`tool`·`model`은 함수에 `NodeMark`(종류, `name`, `description`)만 붙이고 같은 함수를 그대로 돌려줍니다. `@step`처럼 그대로 쓰거나 `@step(name=..., description=...)`처럼 씁니다.
- 노드 id는 `모듈.정규 이름`, 이름은 `name`이 없으면 함수 이름입니다.
- `mark_of(함수)`가 붙은 `NodeMark`(없으면 `None`)를 돌려줍니다.

</details>

<details>
<summary><b>매니페스트 계약 (schema v1)</b></summary>

<br>

`build_manifest(agents, *, version=None, root=None, generated_at=None, all_functions=False)`가 schema v1 매니페스트를 `dict`로 만듭니다. 상수와 검증은 `tystio.viewer.schema`가 소유하며, 이 뷰어가 읽는 형태의 단일 정의입니다.

- **최상위 키:** `schema_version`(`"1"`), `generated_at`, `version`, `agents`, `nodes`, `slots`, `edges`, `diagnostics`. 이 패키지가 만드는 매니페스트의 `slots`는 빈 목록입니다. 뷰어는 `policy`·`catalog`가 있으면 읽고, 없어도 동작합니다.
- **에이전트:** `{"id", "node_id", "entrypoint", "requires"}`와 선택 필드 `inputs`. `inputs`는 실행이 받는 인자를 적은 `{"name", "annotation", "default"}`(`AGENT_INPUT_FIELDS`) 목록입니다. `annotation`과 `default`는 소스 텍스트이거나 `null`이고, `default`가 `null`이면 필수 입력입니다. 이 패키지는 `inputs`를 채우지 않습니다. 어떤 파라미터가 런타임 자신의 것(예: 컨텍스트 인자)인지 아는 런타임이 채웁니다.
- **노드 필드**(`NODE_FIELDS`): `id`, `kind`, `name`, `role`, `description`, `grants`, `requires`, `route`, `dimension`, `location`, `interface`, `calls`, `permission`. 이 패키지가 채우지 않는 선택 필드의 기본값은 `node_record`가 한 곳에서 정합니다. `role`·`route`·`dimension`·`calls`·`permission`은 `null`, `grants`·`requires`는 `[]`입니다.
- **간선:** `{"from", "to", "certainty"}`. `certainty`는 `confirmed`·`possible`·`unresolved`이고 같은 두 노드 사이에서는 가장 강한 값 하나만 남깁니다(`strengthen_edge`). 해결하지 못한 대상은 `unresolved:<식>`(`UNRESOLVED_TARGET_PREFIX`)으로 잇습니다.
- **진단:** `{"level", "code", "message", "node_id"}`. `level`은 `error`·`warning`·`info`이고 이 순서(`LEVEL_RANK`), 그다음 `code`·`node_id`·`message` 순으로 정렬합니다(`Diagnostic`).
- `validate_manifest(manifest)`는 최상위 키, 목록 형식, 에이전트 항목과 `inputs`, 노드 필드, 간선 확실성, 진단 수준을 확인하고 어긋나면 `ManifestError`를 올립니다.

다른 도구가 같은 스키마의 매니페스트를 만들어 이 뷰어로 보려면 `tystio.viewer.schema`의 계약을 따르면 됩니다.

</details>

<details>
<summary><b>분석 규칙</b></summary>

<br>

- 진입 함수에서 시작해 `agent`·`step` 노드의 본문을 따라갑니다. `tool`·`model`은 끝 노드입니다. 표시하지 않은 진입 함수는 에이전트로 봅니다. 프레임워크 에이전트 객체(`manifest.py`의 `FRAMEWORK_AGENT_CLASSES`)는 대입된 변수 이름을 쓰는 `agent` 노드가 되고, 위치는 그 대입문이며, `tools`·`handoffs`·`agents`·`toolsets`의 구성원과 `possible` 간선으로 이어집니다. 그 객체의 메서드 호출(`crew.kickoff()` 등)도 이 노드로 이어집니다. LangGraph의 `StateGraph`·`CompiledStateGraph`는 그래프 노드마다 `step`을 만듭니다. 프로젝트 함수는 자기 id를 유지하고 본문을 따라가며, 표시가 붙은 함수는 그 표시를 따르고, 하위 그래프는 `agent`가 됩니다. 그 밖의 것(`ToolNode`, 라이브러리 함수 등)은 `<그래프 id>.<노드 이름>` 스텝이 되고 따라가지 않습니다. 간선은 `edges`·`waiting_edges`에서 `confirmed`로, 노드의 `ends`와 조건부 간선의 경로 맵에서 `possible`로 만듭니다. `__start__`는 그래프 노드이고 `__end__`는 그리지 않습니다. 또한 에이전트가 아닌 진입 함수나 같은 이름의 에이전트 둘은 `ManifestError`입니다.
- 호출 대상은 클로저·모듈 전역·내장 이름에서 찾고 점 경로를 따라갑니다. `self.method()`와 `Planner().plan()`은 클래스에서 찾습니다.
- 객체의 메서드 호출은 코드가 그 객체의 클래스를 밝힐 때 따라갑니다. 한 번만 대입되는 지역 변수나 매개변수가 클래스 호출(`client = Client()`)이나 클래스 주석(`client: Client`)을 가진 경우, 그 클래스나 상위 클래스의 `__init__`이 속성을 한 번만 클래스 호출(`self.client = Client()`)이나 그런 매개변수(`self.client = client`)로 대입한 경우입니다.
- 표시하지 않은 함수라도 `root`(기본은 현재 작업 디렉터리) 아래이고 `site-packages`·`dist-packages` 밖이면 안으로 따라 들어갑니다. 같은 함수를 두 번 따라가지 않습니다. `all_functions=True`이면 이런 함수가 `function` 노드(`NodeKind.FUNCTION`)가 되고 `step`처럼 본문을 따라가므로, 그 호출이 호출자의 간선으로 합쳐지지 않고 해당 노드의 간선으로 그려집니다.
- 인식하는 프레임워크 도구 데코레이터(`manifest.py`의 `FRAMEWORK_TOOL_DECORATORS`: `langchain_core.tool`, `agents.function_tool`, `mcp`의 `tool`, `pydantic_ai`의 `tool`·`tool_plain`, `crewai.tool`)가 붙은 프로젝트 함수는 `tool` 끝 노드입니다. 데코레이터가 함수 대신 객체를 돌려주면 그 객체를 프로젝트 모듈의 `def`까지 거슬러 찾고, 그 객체의 메서드 호출도 도구로 이어집니다.
- 인자(또는 인자로 넘긴 리스트·튜플·집합의 원소)로 표시된 함수를 넘기면 `possible` 간선을 만듭니다.
- 본문 최상위 호출은 `confirmed`, 분기·반복·`try`·조건 표현식·`and`/`or` 뒤쪽·컴프리헨션·내부 함수 안이거나 앞 문장에 `return`·`raise`가 있으면 `possible`입니다. 첨자 호출, 호출 결과를 다시 호출하는 것(`getattr(o, name)()`, `TOOLS.get(name)()`), 클래스를 모르는 지역 이름 호출, 찾을 수 없는 이름 호출은 `unresolved`입니다.
- 따라가지 못한 메서드 호출은 그리지 않고, 노드마다 `untracked_call` 진단 하나에 위치와 함께 나열합니다. 클래스를 모르는 지역 변수·매개변수·`self` 속성의 메서드나, 프로젝트 함수가 돌려준 값의 메서드(`make_client().ask()`)가 해당합니다. `str`·`bytes`·`list`·`dict`·`set`·`tuple`·`int`·`float`에도 있는 메서드(`append`, `get`, `strip` 등)와 던더 메서드는 빼고, 목록은 처음 8개까지 보여 줍니다.
- 진단 코드: `dynamic_dispatch`·`source_unavailable`(경고), `conditional_call`·`untracked_call`(정보). 메시지는 뷰어 언어와 관계없이 영어입니다.

</details>

<details>
<summary><b>공개 API</b></summary>

<br>

공개 이름은 각 모듈의 `__all__`이며 `tests/test_public_surface.py`가 고정합니다.

| 모듈 | 공개 이름 |
|---|---|
| `tystio.viewer` | `agent`, `step`, `tool`, `model`, `mark_of`, `NodeKind`, `NodeMark`, `build_manifest`, `ManifestError`, `viewer_html` |
| `tystio.viewer.schema` | `MANIFEST_SCHEMA_VERSION`, `UNRESOLVED_TARGET_PREFIX`, `LEVEL_RANK`, `NODE_FIELDS`, `AGENT_INPUT_FIELDS`, `RUN_RESPONSE_FIELDS`, `RUN_STATUSES`, `Diagnostic`, `ManifestError`, `RunContractError`, `node_record`, `strengthen_edge`, `validate_manifest`, `validate_run_request`, `validate_run_response` |
| `tystio.viewer.server` | `LOOPBACK_NAMES`, `RUN_TOKEN_HEADER`, `ManifestSource`, `RunCommand`, `make_server`, `manifest_command`, `viewer_url` |
| `tystio.viewer.analysis` | `Certainty`, `FunctionNode`, `conditional_calls`, `definition_of`, `display_path`, `dotted_path`, `find_function`, `first_line_of`, `interface_of`, `is_local`, `resolve` |
| `tystio.viewer.loader` | `load_reference`, `ReferenceLoadError` |

`viewer_html()`은 뷰어 페이지 HTML 문자열을 돌려줍니다.

</details>

<details>
<summary><b>실행 경로</b></summary>

<br>

뷰어는 에이전트를 실행하지 않습니다. 런타임이 `make_server(source, host, port, allowed_hosts=(), runner=RunCommand(command, root, timeout=300))`로 페이지를 띄우면 `viewer_url(runner)`가 `index.html?manifest=manifest.json&watch=1&run=run&token=<토큰>`이 되고, 페이지는 `agents`에 있는 에이전트마다 실행 패널을 보여 줍니다. 토큰은 런타임이 터미널에 출력하는 이 주소에만 들어갑니다. `/`는 언제나 토큰 없는 `viewer_url()`로 보내므로, `/`로 연 페이지에는 실행 패널이 나오지 않습니다.

- **요청:** `POST /run`, 본문은 `{"agent": <agents[].id>, "input": {<인자>: <값>}}`(`validate_run_request`)입니다. 서버는 이 JSON을 명령의 표준 입력으로 넘깁니다.
- **응답:** 명령은 표준 출력에 JSON 객체 하나를 씁니다. 필드는 `run_id`, `status`(`ok` 또는 `error`), `outcome`, `reason`, `output`, `diagnostics`(텍스트 목록), `trace_id`, `message`입니다(`RUN_RESPONSE_FIELDS`, `validate_run_response`). 텍스트 필드는 `null`일 수 있습니다. 응답이 올바르면 종료 코드와 관계없이 그대로 전달하고, 아니면 종료 코드와 표준 오류 끝부분을 담아 502로 답합니다.
- **검사:** `dev`와 같은 `Host` 검사에 더해, `Origin`이 이 서버여야 하고, `X-Tystio-Run-Token` 헤더(`RUN_TOKEN_HEADER`)가 시작할 때 만든 토큰과 같아야 하며, `Content-Type`은 `application/json`, 본문 길이는 1 MiB 이하로 밝혀야 합니다. 실행은 한 번에 하나만 하고(두 번째는 409), 시간 제한을 넘으면 504, 응답이 4 MiB를 넘으면 502입니다.
- **프레임 차단:** 서버는 페이지를 `Content-Security-Policy: frame-ancestors 'none'`과 `X-Frame-Options: DENY` 헤더와 함께 보냅니다. 그래서 다른 웹페이지가 뷰어를 끼워 넣고 실행 버튼 클릭을 유도할 수 없습니다. `viewer_html()`의 HTML을 다른 서버로 띄우면 이 제한이 없습니다.
- `ManifestSource(command, root)`는 `.py` 파일이 바뀌면 `root`에서 `command`를 실행해 `/manifest.json`을 다시 만듭니다. `dev`가 쓰는 명령은 `manifest_command(references, version, *, all_functions=False)`입니다.

</details>

<details>
<summary><b>네임스페이스 패키지</b></summary>

<br>

`tystio`는 여러 배포본이 함께 쓰는 네임스페이스 패키지(PEP 420)입니다. 이 배포본은 `tystio/viewer`만 담고 `tystio/__init__.py`를 두지 않습니다. 그래서 `tystio-agent`(`tystio.agent`)와 함께 설치해도 두 패키지가 같은 `tystio` 아래에서 함께 import됩니다.

</details>

<details>
<summary><b>시험과 배포</b></summary>

<br>

- 시험은 `tystio.agent`를 가져오지 않으며, `site-packages` 없이 소스만으로 `manifest` 명령이 동작하는지 하위 프로세스로 확인합니다(`tests/test_isolation.py`). 패키지가 표준 라이브러리와 자기 자신만 가져오는지, 의존성이 비어 있는지, 공용 네임스페이스 `src/tystio`에 `__init__.py`가 없는지는 `tests/test_dependencies.py`가 고정합니다.
- `.github/workflows/ci.yml`은 PR과 `main` 푸시마다 Python 3.12·3.13·3.14에서 `make quality`를 실행하고, `structure` job은 이 저장소의 GitHub Action을 `tests/sample_agents.py`에 돌려 봅니다.
- `.github/workflows/publish.yml`은 `v*` 태그를 푸시하면 돕니다. 태그가 `pyproject.toml`의 버전과 같고 태그한 커밋이 `main`에 있을 때만 `make quality`와 `uv build`를 거쳐 TestPyPI, PyPI 순서로 올립니다. 이 워크플로의 액션은 모두 커밋으로 고정합니다. 토큰 없이 Trusted Publishing을 쓰므로 PyPI·TestPyPI에 이 저장소와 `publish.yml`, 환경 이름(`testpypi`, `pypi`)을 신뢰 게시자로 먼저 등록해야 합니다. `tystio-viewer` 0.3.0처럼 새 프로젝트 이름으로 처음 올릴 때는 프로젝트가 아직 없으므로 대기 중인 게시자(pending publisher)로 등록합니다.
- sdist에는 `src/tystio`, `tests`, `README.md`, `LICENSE`, `pyproject.toml`만 들어가고, wheel에는 `tystio/viewer`만 들어갑니다.

</details>

<br>

## 라이선스

[Apache License 2.0](https://github.com/motif-agent/motif-viewer/blob/main/LICENSE)

<br>

<div align="center">

<img src="https://raw.githubusercontent.com/motif-agent/motif-viewer/main/.github/assets/logo.svg" alt="tystio viewer 로고" width="56">

<p><b>See the shape of your agent.</b></p>

<p><sub>tystio viewer가 에이전트를 이해하는 데 도움이 되었다면, Star 하나가 다른 개발자들이 이 프로젝트를 찾는 데 도움이 됩니다.</sub></p>

<p>
<a href="https://github.com/motif-agent/motif-viewer"><b>GitHub에서 Star 누르기</b></a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="https://motif-agent.github.io/motif-agent">문서</a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="https://pypi.org/project/tystio-viewer/">PyPI</a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="https://github.com/motif-agent/motif-viewer/issues">Issues</a>
&nbsp;&nbsp;·&nbsp;&nbsp;
<a href="https://github.com/motif-agent/motif-agent">tystio-agent</a>
</p>

</div>
