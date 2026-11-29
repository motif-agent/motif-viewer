# motif-viewer

[English](https://github.com/motif-agent/motif-viewer/blob/main/README.md) | 한국어

일반 Python 함수에 데코레이터만 붙이면 에이전트 구조 그래프를 브라우저에서 보여 주는 뷰어다. 표준 라이브러리만 쓰며(`dependencies = []`) 본체 패키지 `motif.agent`(motif-agent)를 가져오지 않는다. 의존 방향은 `motif.agent → motif.viewer` 한쪽뿐이다. import 이름은 `motif.viewer`, 명령은 `motif-viewer`다. Python 3.12 이상이 필요하다.

## 설치

```
pip install motif-viewer
```

`python -m motif.viewer`로도 실행한다. 설치 파일에는 뷰어 페이지(`index.html`)가 들어 있어 따로 받을 것이 없다.

## 네임스페이스

`motif`는 여러 배포본이 함께 쓰는 네임스페이스 패키지(PEP 420)다. 이 배포본은 `motif/viewer`만 담고 `motif/__init__.py`를 두지 않는다. 그래서 `motif-agent`(`motif.agent`)와 함께 설치해도 두 패키지가 같은 `motif` 아래에서 함께 import된다.

## 표시용 데코레이터

```python
from motif.viewer import agent, model, step, tool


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

- `agent`·`step`·`tool`·`model`은 함수에 `NodeMark`(종류, `name`, `description`)만 붙이고 같은 함수를 그대로 돌려준다. 호출 방식과 결과는 바뀌지 않는다. `@step`처럼 그대로 쓰거나 `@step(name=..., description=...)`처럼 쓴다.
- 노드 id는 `모듈.정규 이름`, 이름은 `name`이 없으면 함수 이름이다.
- `mark_of(함수)`가 붙은 `NodeMark`(없으면 `None`)를 돌려준다.

## CLI

```
motif-viewer manifest my_agent:rag [module:attribute ...] [-o manifest.json] [--version V]
motif-viewer dev my_agent:rag [--host 127.0.0.1] [--port 8000] [--allow-host HOST ...] [--version V]
motif-viewer page -o viewer_dir [--manifest manifest.json] [--audit audit.jsonl]
```

- `module:attribute`는 에이전트 함수 하나나 그 리스트·튜플을 가리킨다. 모듈은 현재 작업 디렉터리에서도 찾는다(`motif.viewer.loader.load_reference`). 성공은 0, 사용법 오류는 2, 실패는 1이다.
- `manifest`는 매니페스트 JSON을 표준 출력이나 `-o` 파일에 쓴다.
- `dev`는 로컬 서버를 띄우고 `http://<host>:<port>/index.html?manifest=manifest.json&watch=1` 주소를 출력한다. `/index.html`(뷰어)과 `/manifest.json` 말고는 404다. `/manifest.json`을 요청할 때마다 현재 작업 디렉터리의 `.py` 파일 수정 시각과 크기를 보고, 바뀌었으면 별도 프로세스로 매니페스트를 다시 만든다. DNS 리바인딩을 막으려고 허용하지 않은 `Host` 헤더는 403으로 거절하며, `--host`가 loopback이 아니면 stderr에 경고를 낸다.
- `page`는 이미 만든 매니페스트 JSON과 감사 로그 JSONL(예: 본체 패키지의 매니페스트 명령·`JsonlAuditSink` 출력)을 보는 정적 페이지를 만든다. 디렉터리에 `index.html`을 쓰고 입력 파일을 그 옆에 복사한 뒤, 열 주소와 `python -m http.server --bind 127.0.0.1` 명령을 출력한다. 입력 파일이 없거나 이름이 겹치면, 출력 위치가 심볼릭 링크면 쓰지 않고 사용법 오류(2)다.

## 매니페스트 계약

`build_manifest(agents, *, version=None, root=None, generated_at=None)`가 schema v1 JSON(dict)을 만든다. 상수와 검증은 `motif.viewer.schema`가 소유하며, 이 뷰어가 읽는 형태의 단일 정의다.

- 최상위 키: `schema_version`(`"1"`), `generated_at`, `version`, `agents`, `nodes`, `slots`, `edges`, `diagnostics`. 이 패키지가 만드는 매니페스트의 `slots`는 빈 목록이다. 뷰어는 `policy`·`catalog`가 있으면 그리고 없어도 읽는다.
- 노드 필드(`NODE_FIELDS`): `id`, `kind`, `name`, `role`, `description`, `grants`, `requires`, `route`, `dimension`, `location`, `interface`, `calls`, `permission`. 이 패키지가 채우지 않는 선택 필드(`role`·`route`·`dimension`·`calls`·`permission`은 `null`, `grants`·`requires`는 `[]`)의 기본값은 `node_record`가 한 곳에서 정한다.
- 간선: `{"from", "to", "certainty"}`. `certainty`는 `confirmed`·`possible`·`unresolved`이고 같은 두 노드 사이에서는 가장 강한 값 하나만 남긴다(`strengthen_edge`). 해결하지 못한 대상은 `unresolved:<식>`(`UNRESOLVED_TARGET_PREFIX`)으로 잇는다.
- 진단: `{"level", "code", "message", "node_id"}`. `level`은 `error`·`warning`·`info`이고 이 순서(`LEVEL_RANK`), 그다음 `code`·`node_id`·`message` 순으로 정렬한다(`Diagnostic`).
- `validate_manifest(manifest)`는 최상위 키, 목록 형식, 노드 필드, 간선 확실성, 진단 수준을 확인하고 어긋나면 `ManifestError`를 올린다.

### 분석 규칙

- 진입 함수에서 시작해 `agent`·`step` 노드의 본문을 따라간다. `tool`·`model`은 끝 노드다. 표시하지 않은 진입 함수는 에이전트로 보며, 에이전트가 아닌 진입 함수나 같은 이름의 에이전트 둘은 `ManifestError`다.
- 호출 대상은 클로저·모듈 전역·내장 이름에서 찾고 점 경로를 따라간다. `self.method()`와 `Planner().plan()`은 클래스에서 찾는다.
- 표시하지 않은 함수라도 `root`(기본은 현재 작업 디렉터리) 아래이고 `site-packages`·`dist-packages` 밖이면 안으로 따라 들어간다. 같은 함수를 두 번 따라가지 않는다.
- 인자(또는 인자로 넘긴 리스트·튜플·집합의 원소)로 표시된 함수를 넘기면 `possible` 간선을 만든다.
- 본문 최상위 호출은 `confirmed`, 분기·반복·`try`·조건 표현식·`and`/`or` 뒤쪽·컴프리헨션·내부 함수 안이거나 앞 문장에 `return`·`raise`가 있으면 `possible`이다. 첨자 호출, 지역 이름 호출, 찾을 수 없는 이름 호출은 `unresolved`다.
- 진단 코드: `dynamic_dispatch`·`source_unavailable`(경고), `conditional_call`(정보).

## 공개 API

공개 이름은 각 모듈의 `__all__`이며 `tests/test_public_surface.py`가 고정한다.

| 모듈 | 공개 이름 |
|---|---|
| `motif.viewer` | `agent`, `step`, `tool`, `model`, `mark_of`, `NodeKind`, `NodeMark`, `build_manifest`, `ManifestError`, `viewer_html` |
| `motif.viewer.schema` | `MANIFEST_SCHEMA_VERSION`, `UNRESOLVED_TARGET_PREFIX`, `LEVEL_RANK`, `NODE_FIELDS`, `Diagnostic`, `ManifestError`, `node_record`, `strengthen_edge`, `validate_manifest` |
| `motif.viewer.analysis` | `Certainty`, `FunctionNode`, `conditional_calls`, `definition_of`, `display_path`, `dotted_path`, `find_function`, `interface_of`, `is_local`, `resolve` |
| `motif.viewer.loader` | `load_reference`, `ReferenceLoadError` |

`viewer_html()`은 뷰어 페이지 HTML 문자열을 돌려준다. 다른 도구가 같은 스키마의 매니페스트를 만들어 이 뷰어로 보려면 `motif.viewer.schema`의 계약을 따르면 된다.

## 뷰어가 읽는 감사 기록

뷰어 페이지는 JSON Lines 감사 기록도 읽는다. 각 줄은 문자열 `schema_version`·`event_id`·`timestamp`·`event_type`·`run_id`를 가져야 하고, `event_type`은 페이지에 적힌 알려진 이벤트 목록(`run.started` 등 15종) 안에 있어야 한다. 목록 밖 이벤트나 형식이 틀린 줄은 건너뛰고 건너뛴 수를 센다.

## 시험

```
uv sync
make quality
```

`make quality`는 ruff 검사·서식, mypy strict, 커버리지 90% 이상의 pytest를 차례로 실행한다. 시험은 `motif.agent`를 가져오지 않으며, `site-packages` 없이 소스만으로 `manifest` 명령이 동작하는지 하위 프로세스로 확인한다(`tests/test_isolation.py`). 패키지가 표준 라이브러리와 자기 자신만 가져오는지, 의존성이 비어 있는지, 공용 네임스페이스 `src/motif`에 `__init__.py`가 없는지는 `tests/test_dependencies.py`가 고정한다.

## 배포

- `.github/workflows/ci.yml`은 PR과 `main` 푸시마다 Python 3.12·3.13에서 `make quality`를 실행한다.
- `.github/workflows/publish.yml`은 `v*` 태그를 푸시하면 `make quality`와 `uv build`를 거쳐 TestPyPI, PyPI 순서로 올린다. 토큰 없이 Trusted Publishing을 쓰므로 PyPI·TestPyPI에 이 저장소와 `publish.yml`, 환경 이름(`testpypi`, `pypi`)을 신뢰 게시자로 먼저 등록해야 한다.
- sdist에는 `src/motif`, `tests`, `README.md`, `README.ko.md`, `LICENSE`, `pyproject.toml`만 들어가고, wheel에는 `motif/viewer`만 들어간다.
