# tystio-viewer 기여 안내

개발 환경, 검사, 프로젝트 규칙은 [README의 기여하기 절](README.ko.md#기여하기)에 있습니다. 요약하면 다음과 같습니다.

```bash
git clone https://github.com/motif-agent/motif-viewer.git
cd motif-viewer
uv sync --frozen
make quality
```

| 하려는 일 | 명령 |
|---|---|
| 시험 파일 하나 | `uv run pytest tests/test_diff.py` |
| 시험 하나 | `uv run pytest tests/test_diff.py -k <시험 이름의 낱말>` |
| 린트와 서식 검사 | `make lint` |
| 타입 검사 | `make typecheck` |

- `[project] dependencies`는 비워 두고, `tystio.agent`를 가져오지 않으며, `README.md`와 `README.ko.md`를 함께 고칩니다.
- 공개 이름을 바꾸면 `tests/test_public_surface.py`를 고치고, 이 이름에 의존하는 tystio-agent와 버전을 맞춥니다.
- 잘못 풀리는 호출은 가장 작은 코드 조각과 그 코드가 만든 매니페스트로 알려 주면 바로 시험이 됩니다.

참여하면 [행동 강령](CODE_OF_CONDUCT.md)을 따르는 것으로 봅니다. 보안 문제는 [SECURITY.md](SECURITY.md)에 따라 비공개로 알려 주세요. 프로젝트 전체 운영 원칙은 [tystio-agent의 GOVERNANCE.md](https://github.com/motif-agent/motif-agent/blob/main/GOVERNANCE.md)에 있습니다.
