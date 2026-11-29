# Repository rules

## Code style
- Do not write comments in code: no `#` comments and no docstrings. Directive comments that tools require (`# type: ignore`, `# noqa`, `# pragma`, `# fmt`, shebang, encoding) are the only exception.
- Make names carry the meaning instead of explaining them in comments.
- Error and exception messages are written in English in the form `file: path: reason`, where `file` is the real module path (for example `motif/viewer/cli.py: page: reason`).
- Documentation lives in `README.md` (English, shown on PyPI) and `README.ko.md` (Korean). Keep both in sync; they describe the current code only.
- Run `make quality` before every commit.
- 설명은 무조건 한글로

## 설계 원칙
- 표준 라이브러리만 쓴다. `[project] dependencies`는 비어 있어야 한다.
- 의존 방향은 `motif.agent → motif.viewer` 한쪽뿐이다. 이 저장소의 코드와 시험은 `motif.agent`를 가져오지 않는다.
- `motif`는 공용 네임스페이스다. `src/motif/__init__.py`를 만들지 않는다.
- 공개 이름은 각 모듈의 `__all__`이 정하며 `tests/test_public_surface.py`가 고정한다. 본체 패키지가 쓰는 이름을 바꾸면 motif-agent와 함께 버전을 맞춘다.
- 실제 요구사항이 없는 추상화, Protocol, Registry, Manager, Engine을 만들지 않는다.

## 승인이 필요한 작업
- main 병합, 패키지 배포, 버전 태그, 원격 브랜치 삭제, 강제 푸시는 사용자의 명시적인 승인 이후에만 수행한다.
