import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "src"


def run_without_site_packages(*arguments: str) -> subprocess.CompletedProcess[str]:
    environment = {**os.environ, "PYTHONPATH": str(SOURCE)}
    return subprocess.run(
        [sys.executable, "-S", *arguments],
        cwd=HERE,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )


def test_the_package_cannot_reach_the_agent_package_when_site_packages_is_absent() -> None:
    completed = run_without_site_packages("-c", "import tystio.agent")
    assert completed.returncode != 0
    assert "No module named 'tystio.agent'" in completed.stderr


def test_the_manifest_command_works_with_only_the_standard_library_and_the_package() -> None:
    completed = run_without_site_packages("-m", "tystio.viewer", "manifest", "sample_agents:rag")
    assert completed.returncode == 0, completed.stderr
    manifest = json.loads(completed.stdout)
    assert manifest["schema_version"] == "1"
    assert [agent["id"] for agent in manifest["agents"]] == ["rag"]


def test_importing_the_package_loads_no_agent_module() -> None:
    completed = run_without_site_packages(
        "-c",
        "import sys, tystio.viewer; "
        "print(sorted(m for m in sys.modules if m.split('.')[:2] == ['tystio', 'agent']))",
    )
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == "[]"
