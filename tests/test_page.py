import re
from importlib.resources import files

import pytest

from motif.viewer import viewer_html


def test_the_package_carries_the_viewer_page() -> None:
    assert files("motif.viewer").joinpath("index.html").is_file()
    assert viewer_html().startswith("<!DOCTYPE html>")


@pytest.mark.parametrize(
    "pattern",
    [r"https?://", r"<script[^>]*\ssrc\s*=", r"<link\b", r"@import", r"url\(\s*['\"]?[a-z]+:"],
)
def test_the_viewer_page_loads_nothing_from_the_network(pattern: str) -> None:
    assert re.search(pattern, viewer_html(), re.IGNORECASE) is None


@pytest.mark.parametrize("sink", ["innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"])
def test_the_viewer_page_never_parses_file_text_as_markup(sink: str) -> None:
    assert sink not in viewer_html()


def test_the_release_gate_is_drawn_only_for_a_manifest_with_a_policy() -> None:
    page = viewer_html()
    assert "hasPolicy: isObject(raw.policy)" in page
    assert "if (manifest.hasPolicy) items.set(GATE_ID" in page
    assert "if (m.hasPolicy) renderPolicy(body);" in page


def test_the_viewer_page_labels_steps_and_models() -> None:
    page = viewer_html()
    assert (
        'step: "스텝"' in page and 'model: "모델"' in page and '"model-slot": "모델 슬롯"' in page
    )


def test_the_viewer_page_polls_the_manifest_in_watch_mode() -> None:
    page = viewer_html()
    assert 'get("watch") === "1"' in page and "function watchManifest(initial)" in page


def test_the_viewer_page_shows_the_node_interface() -> None:
    page = viewer_html()
    assert "interface: normalizeInterface(n.interface)" in page
    assert "renderInterface(body, node.interface);" in page


def test_the_viewer_page_lists_and_searches_the_block_catalog() -> None:
    page = viewer_html()
    assert "catalog = list(raw.catalog)" in page
    assert "renderCatalog(body);" in page
    assert "function catalogMatches(entry, filter)" in page
    assert "renderInterface(body, entry.interface);" in page


def test_the_viewer_page_shows_the_node_call_scope() -> None:
    page = viewer_html()
    assert "calls: Array.isArray(n.calls) ? texts(n.calls) : null" in page
    assert '["호출 범위(calls)", callScope(node.calls)]' in page


def test_the_watch_poll_releases_its_busy_flag_even_when_a_refresh_throws() -> None:
    page = viewer_html()
    assert "} finally {\n      busy = false;\n    }" in page
