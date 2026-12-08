import json
import subprocess
import sys
from pathlib import Path

import pytest

from motif.viewer import viewer_html
from motif.viewer.cli import main

APP = """
from motif.viewer import agent, step


@step
def answer(question):
    return question


@agent
def {name}(question):
    return answer(question)


AGENTS = [{name}]
"""


def write_app(directory: Path, module: str, name: str = "rag") -> None:
    (directory / f"{module}.py").write_text(APP.format(name=name), encoding="utf-8")


def test_manifest_prints_the_graph_of_the_named_agent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write_app(tmp_path, "cli_app_print")
    monkeypatch.chdir(tmp_path)
    assert main(["manifest", "cli_app_print:rag", "--version", "2.0"]) == 0
    manifest = json.loads(capsys.readouterr().out)
    assert manifest["version"] == "2.0"
    assert manifest["edges"] == [
        {"from": "cli_app_print.rag", "to": "cli_app_print.answer", "certainty": "confirmed"}
    ]
    assert manifest["nodes"][0]["location"]["file"] == "cli_app_print.py"


def test_manifest_accepts_a_list_of_agents_and_writes_a_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_app(tmp_path, "cli_app_list")
    monkeypatch.chdir(tmp_path)
    assert main(["manifest", "cli_app_list:AGENTS", "-o", "manifest.json"]) == 0
    manifest = json.loads((tmp_path / "manifest.json").read_text("utf-8"))
    assert [agent["id"] for agent in manifest["agents"]] == ["rag"]


@pytest.mark.parametrize(
    "reference",
    ["no_separator", "missing_module_for_viewer:rag", "json:not_there", "json:__name__"],
)
def test_a_bad_reference_is_a_usage_error(
    reference: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["manifest", reference]) == 2
    assert capsys.readouterr().err.startswith(f"motif/viewer/cli.py: {reference}: ")


def test_an_entry_that_is_not_an_agent_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write_app(tmp_path, "cli_app_step")
    monkeypatch.chdir(tmp_path)
    assert main(["manifest", "cli_app_step:answer"]) == 1
    assert "is a step node, not an agent" in capsys.readouterr().err


def test_dev_reports_a_port_that_cannot_be_bound(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write_app(tmp_path, "cli_app_port")
    monkeypatch.chdir(tmp_path)
    assert main(["dev", "cli_app_port:rag", "--host", "203.0.113.1", "--port", "1"]) == 1
    assert capsys.readouterr().err.startswith("motif/viewer/cli.py: dev: 203.0.113.1:1: ")


def test_the_module_runs_as_a_command(tmp_path: Path) -> None:
    write_app(tmp_path, "cli_app_module")
    completed = subprocess.run(
        [sys.executable, "-m", "motif.viewer", "manifest", "cli_app_module:rag"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert json.loads(completed.stdout)["agents"][0]["node_id"] == "cli_app_module.rag"


class StoppedServer:
    server_port = 8000

    def serve_forever(self) -> None:
        raise KeyboardInterrupt

    def server_close(self) -> None:
        return None


@pytest.mark.parametrize(
    ("host", "warned"),
    [("127.0.0.1", False), ("localhost", False), ("::1", False), ("0.0.0.0", True), ("", True)],
)
def test_dev_warns_when_it_binds_beyond_loopback(
    host: str,
    warned: bool,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    write_app(tmp_path, f"cli_app_warn_{abs(hash(host))}")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("motif.viewer.cli.make_server", lambda *args, **kwargs: StoppedServer())
    reference = f"cli_app_warn_{abs(hash(host))}:rag"
    assert main(["dev", reference, "--host", host]) == 0
    err = capsys.readouterr().err
    assert err.startswith(f"motif/viewer/cli.py: dev: {host}: ") is warned
    assert ("is not a loopback address" in err) is warned


def run_page(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, str, str]:
    code = main(["page", *argv])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_page_writes_the_viewer_and_copies_the_manifest_beside_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    inputs = tmp_path / "in"
    inputs.mkdir()
    manifest = inputs / "my manifest.json"
    manifest.write_text("{}", encoding="utf-8")
    site = tmp_path / "site"
    code, out, _ = run_page(capsys, "-o", str(site), "--manifest", str(manifest))
    assert code == 0
    assert (site / "index.html").read_text("utf-8") == viewer_html()
    assert (site / "my manifest.json").read_text("utf-8") == "{}"
    assert "index.html?manifest=my+manifest.json" in out
    assert "python -m http.server" in out


def test_page_no_longer_takes_an_audit_log(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as raised:
        main(["page", "-o", str(tmp_path), "--audit", "audit.jsonl"])
    assert raised.value.code == 2
    assert "--audit" in capsys.readouterr().err
    assert not (tmp_path / "index.html").exists()


def test_page_without_inputs_and_rerun_in_place(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, out, _ = run_page(capsys, "-o", str(tmp_path))
    assert code == 0
    assert "Page: index.html\n" in out
    manifest = tmp_path / "manifest.json"
    manifest.write_text("{}", encoding="utf-8")
    code, _, _ = run_page(capsys, "-o", str(tmp_path), "--manifest", str(manifest))
    assert code == 0
    assert manifest.read_text("utf-8") == "{}"


def test_page_refuses_missing_and_clashing_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code, _, err = run_page(capsys, "-o", str(tmp_path / "s"), "--manifest", "nope.json")
    assert (code, err.strip()) == (2, "motif/viewer/cli.py: page: nope.json: file not found")
    page = tmp_path / "index.html"
    page.write_text("{}", encoding="utf-8")
    code, _, err = run_page(capsys, "-o", str(tmp_path / "s"), "--manifest", str(page))
    assert code == 2
    assert "file name index.html is already taken" in err
    assert not (tmp_path / "s").exists()


def test_page_prints_a_loopback_server_command_with_a_quoted_directory(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    site = tmp_path / "my site"
    code, out, _ = run_page(capsys, "-o", str(site))
    assert code == 0
    assert f"python -m http.server --bind 127.0.0.1 --directory '{site}' 8000" in out


@pytest.mark.parametrize("linked", ["index.html", "manifest.json"])
def test_page_refuses_to_write_through_a_symlink_in_the_output_directory(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], linked: str
) -> None:
    manifest = tmp_path / "manifest.json"
    manifest.write_text("{}", encoding="utf-8")
    victim = tmp_path / "victim.txt"
    victim.write_text("precious", encoding="utf-8")
    site = tmp_path / "site"
    site.mkdir()
    (site / linked).symlink_to(victim)
    code, _, err = run_page(capsys, "-o", str(site), "--manifest", str(manifest))
    assert code == 2
    assert f"motif/viewer/cli.py: page: {site / linked}: " in err
    assert victim.read_text("utf-8") == "precious"


PLAIN_APP = """
def lookup(question):
    return question


def answer(question):
    return lookup(question)
"""


def test_manifest_draws_unmarked_functions_with_the_all_functions_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "cli_plain_app.py").write_text(PLAIN_APP, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert main(["manifest", "cli_plain_app:answer"]) == 0
    assert json.loads(capsys.readouterr().out)["edges"] == []
    assert main(["manifest", "cli_plain_app:answer", "--all-functions"]) == 0
    manifest = json.loads(capsys.readouterr().out)
    assert manifest["edges"] == [
        {"from": "cli_plain_app.answer", "to": "cli_plain_app.lookup", "certainty": "confirmed"}
    ]
    assert [n["kind"] for n in manifest["nodes"]] == ["agent", "function"]


FRAMEWORK_AGENT_APP = """
class Agent:
    def __init__(self, tools):
        self.tools = tools


Agent.__module__ = "agents.agent"
triage = Agent([])
"""


def test_manifest_accepts_a_framework_agent_object(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "cli_framework_app.py").write_text(FRAMEWORK_AGENT_APP, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert main(["manifest", "cli_framework_app:triage"]) == 0
    manifest = json.loads(capsys.readouterr().out)
    assert manifest["agents"][0]["entrypoint"] == "cli_framework_app:triage"
    assert main(["manifest", "cli_framework_app:Agent.__init__.__code__"]) == 2
    assert "is not a callable, a framework agent" in capsys.readouterr().err


def test_manifest_prints_a_mermaid_flowchart(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write_app(tmp_path, "cli_app_mermaid")
    monkeypatch.chdir(tmp_path)
    assert main(["manifest", "cli_app_mermaid:rag", "--format", "mermaid"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "flowchart TD",
        '    n0["step: answer"]',
        '    n1(["agent: rag"])',
        "    n1 --> n0",
        "    classDef agent stroke-width:2px",
        "    class n1 agent",
    ]


def write_manifests(directory: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    write_app(directory, "cli_app_diff")
    monkeypatch.chdir(directory)
    assert main(["manifest", "cli_app_diff:rag", "-o", "old.json"]) == 0
    assert main(["manifest", "cli_app_diff:rag", "--all-functions", "-o", "same.json"]) == 0
    (directory / "empty.json").write_text(
        json.dumps(
            {
                **json.loads((directory / "old.json").read_text("utf-8")),
                "agents": [],
                "nodes": [],
                "edges": [],
            }
        ),
        encoding="utf-8",
    )


def test_diff_reports_changes_in_each_format(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write_manifests(tmp_path, monkeypatch)
    assert main(["diff", "old.json", "same.json"]) == 0
    assert capsys.readouterr().out == "No structural changes.\n"
    assert main(["diff", "empty.json", "old.json", "--exit-code"]) == 1
    assert capsys.readouterr().out.startswith("Summary: nodes +2 -0, edges +1 -0")
    assert main(["diff", "old.json", "same.json", "--exit-code"]) == 0
    capsys.readouterr()
    assert main(["diff", "empty.json", "old.json", "--format", "json"]) == 0
    assert json.loads(capsys.readouterr().out)["nodes"]["added"] == [
        "cli_app_diff.answer",
        "cli_app_diff.rag",
    ]
    assert main(["diff", "empty.json", "old.json", "--format", "markdown", "-o", "c.md"]) == 0
    assert "```mermaid" in (tmp_path / "c.md").read_text("utf-8")


def test_diff_refuses_missing_and_invalid_manifests(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write_manifests(tmp_path, monkeypatch)
    (tmp_path / "broken.json").write_text("{", encoding="utf-8")
    (tmp_path / "wrong.json").write_text("{}", encoding="utf-8")
    assert main(["diff", "missing.json", "old.json"]) == 2
    assert capsys.readouterr().err.startswith("motif/viewer/cli.py: diff: missing.json: file")
    assert main(["diff", "broken.json", "old.json"]) == 1
    assert "diff: broken.json: not JSON" in capsys.readouterr().err
    assert main(["diff", "old.json", "wrong.json"]) == 1
    assert capsys.readouterr().err.startswith("motif/viewer/cli.py: diff: wrong.json: ")
