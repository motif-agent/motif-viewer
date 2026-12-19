# Contributing to tystio-viewer

The setup, the checks and the project rules are in the [Contributing section of the README](README.md#contributing). In short:

```bash
git clone https://github.com/motif-agent/motif-viewer.git
cd motif-viewer
uv sync --frozen
make quality
```

| You want to | Run |
|---|---|
| one test file | `uv run pytest tests/test_diff.py` |
| one test | `uv run pytest tests/test_diff.py -k <words from the test name>` |
| lint and format check | `make lint` |
| the type checker | `make typecheck` |

- Keep `[project] dependencies` empty, never import `tystio.agent`, and change `README.md` and `README.ko.md` together.
- A public name change updates `tests/test_public_surface.py` and is coordinated with tystio-agent, which depends on these names.
- A wrongly resolved call is best reported with the smallest snippet and the manifest it produced; it becomes a test.

By taking part you agree to the [Code of Conduct](CODE_OF_CONDUCT.md). Report vulnerabilities privately as described in [SECURITY.md](SECURITY.md). Project-wide governance is in [tystio-agent's GOVERNANCE.md](https://github.com/motif-agent/motif-agent/blob/main/GOVERNANCE.md).
