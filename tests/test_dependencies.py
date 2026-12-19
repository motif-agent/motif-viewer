import ast
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMESPACE = ROOT / "src" / "tystio"
PACKAGE = NAMESPACE / "viewer"
TESTS = ROOT / "tests"


def imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            names.add(node.module or "")
    return names


def distribution_of(name: str) -> str:
    segments = name.split(".")
    if segments[0] == "tystio":
        return ".".join(segments[:2])
    return segments[0]


def is_standard_library(name: str) -> bool:
    return name.split(".")[0] in sys.stdlib_module_names


def test_the_namespace_directory_has_no_init_module() -> None:
    assert not (NAMESPACE / "__init__.py").exists()


def test_the_package_imports_only_the_standard_library_and_itself() -> None:
    modules = sorted(PACKAGE.rglob("*.py"))
    assert modules
    for path in modules:
        for name in imported_modules(path):
            allowed = is_standard_library(name) or distribution_of(name) == "tystio.viewer"
            assert allowed, f"tystio/viewer/{path.name} imports {name}"


def test_the_tests_never_import_the_agent_package() -> None:
    modules = sorted(TESTS.glob("*.py"))
    assert modules
    for path in modules:
        for name in imported_modules(path):
            assert distribution_of(name) != "tystio.agent", f"tests/{path.name} imports {name}"


def test_the_package_declares_no_dependencies() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["dependencies"] == []
