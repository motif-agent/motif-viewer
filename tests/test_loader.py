import os
import sys
from pathlib import Path

import pytest

from tystio.viewer.loader import ReferenceLoadError, load_reference

HERE = Path(__file__).resolve().parent


@pytest.mark.parametrize("reference", ["no-colon", ":attribute", "module:"])
def test_a_reference_without_module_and_attribute_is_refused(reference: str) -> None:
    with pytest.raises(ReferenceLoadError, match="expected 'module:thing'"):
        load_reference(reference, expected="'module:thing'")


def test_the_attribute_path_is_followed_through_nested_names(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.syspath_prepend(str(HERE))
    assert load_reference("sample_agents:rag.__name__", expected="x") == "rag"


@pytest.mark.parametrize("reference", ["missing_module_for_loader:x", "sample_agents:missing"])
def test_a_missing_module_or_attribute_is_a_load_error(
    monkeypatch: pytest.MonkeyPatch, reference: str
) -> None:
    monkeypatch.syspath_prepend(str(HERE))
    with pytest.raises(ReferenceLoadError):
        load_reference(reference, expected="x")


def test_the_working_directory_is_searched_first_when_it_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    working_directory = os.getcwd()
    monkeypatch.setattr(sys, "path", [p for p in sys.path if p != working_directory])
    with pytest.raises(ReferenceLoadError):
        load_reference("no_such_module_for_loader:x", expected="x")
    assert sys.path[0] == working_directory


def test_the_load_error_names_its_module_and_keeps_the_reason_apart() -> None:
    with pytest.raises(ReferenceLoadError) as raised:
        load_reference("no-colon", expected="'module:thing'")
    assert str(raised.value) == "tystio/viewer/loader.py: no-colon: expected 'module:thing'"
    assert (raised.value.reference, raised.value.reason) == ("no-colon", "expected 'module:thing'")


def test_a_module_that_fails_while_loading_is_reported_with_the_cause(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "needs_secret_module.py").write_text(
        "import os\nKEY = os.environ['TYSTIO_VIEWER_ABSENT_KEY']\n", encoding="utf-8"
    )
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ReferenceLoadError) as raised:
        load_reference("needs_secret_module:KEY", expected="x")
    assert raised.value.reason == "loading raised KeyError: 'TYSTIO_VIEWER_ABSENT_KEY'"
