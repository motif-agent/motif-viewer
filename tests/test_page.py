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
    assert '"kind.step": "Step"' in page and '"kind.step": "스텝"' in page
    assert '"kind.model-slot": "Model slot"' in page and '"kind.model-slot": "모델 슬롯"' in page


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
    assert (
        '[t("field.calls"), node.kind === "agent" || node.calls !== null ? callScope(node.calls) '
        ': undefined, "help.calls"]'
    ) in page


def test_the_viewer_panel_hides_explanations_until_asked_and_leaves_out_empty_sections() -> None:
    page = viewer_html()
    assert 'el("dd", { class: "hint", hidden: true, text: t(help) })' in page
    assert '"aria-expanded": "false"' in page
    assert "if (!groups.length) return;" in page
    assert "if (!entries.length) return;" in page
    assert 'el("details", { class: "file-info" }' in page


def test_the_viewer_panel_names_a_slot_by_its_target_and_splits_callers_from_callees() -> None:
    page = viewer_html()
    assert 'el("span", { class: "name", text: slot.target || slot.id })' in page
    assert 'section(t("connections.in"), incoming, e => e.from);' in page
    assert 'section(t("connections.out"), outgoing, e => e.to);' in page
    assert '"certainty.possible": "조건부 호출"' in page
    assert "badge.slot" not in page


def test_the_watch_poll_releases_its_busy_flag_even_when_a_refresh_throws() -> None:
    page = viewer_html()
    assert "} finally {\n      busy = false;\n    }" in page


@pytest.mark.parametrize(
    "removed",
    ["audit", "감사", "KNOWN_EVENT_TYPES", "run_id === state", "실행 오버레이", "renderTimeline"],
)
def test_the_viewer_page_no_longer_reads_audit_logs(removed: str) -> None:
    assert removed not in viewer_html()


def test_the_run_panel_appears_only_when_the_page_is_given_a_run_path() -> None:
    page = viewer_html()
    assert 'const path = params.get("run");' in page
    assert "if (state.run) renderRunPanel(body, agent);" in page


def test_the_run_request_carries_the_token_header_the_server_checks() -> None:
    from motif.viewer.server import RUN_TOKEN_HEADER

    page = viewer_html()
    assert f'const RUN_TOKEN_HEADER = "{RUN_TOKEN_HEADER}";' in page
    assert '"Content-Type": "application/json", [RUN_TOKEN_HEADER]: state.run.token' in page
    assert 'method: "POST", credentials: "same-origin", redirect: "error"' in page


def test_the_run_panel_reads_agent_inputs_from_the_manifest() -> None:
    page = viewer_html()
    assert "inputs: Array.isArray(a.inputs)" in page
    assert "function renderRunResult(record)" in page


def message_keys(page: str, language: str) -> set[str]:
    table = page[page.index("const MESSAGES = {") : page.index("const LANGUAGE")]
    following = {"en": "  ko: {", "ko": "\n};"}[language]
    section = table[table.index(f"  {language}: {{") : table.index(following)]
    return set(re.findall(r'^    "([^"]+)":', section, re.MULTILINE))


def test_every_viewer_message_exists_in_english_and_korean() -> None:
    page = viewer_html()
    english = message_keys(page, "en")
    assert english and english == message_keys(page, "ko")
    used = set(re.findall(r'\bt\("([^"]+)"', page)) | set(re.findall(r'data-i18n="([^"]+)"', page))
    assert used <= english


def test_the_viewer_text_outside_the_message_table_is_not_korean() -> None:
    page = viewer_html()
    outside = page[: page.index("const MESSAGES = {")] + page[page.index("const LANGUAGE") :]
    assert not re.search("[가-힣]", outside)


def test_the_viewer_language_follows_the_query_and_then_the_browser() -> None:
    page = viewer_html()
    assert 'new URLSearchParams(location.search).get("lang")' in page
    assert '.startsWith("ko") ? "ko" : "en"' in page


def test_the_viewer_folds_a_node_and_focuses_on_what_a_node_reaches() -> None:
    page = viewer_html()
    assert "function layoutGraph(graph, view)" in page
    assert "if (view.focus) return reachedFrom(graph, [view.focus], view.collapsed);" in page
    assert (
        "if (state.graph.outgoing.get(item.id).length) group.appendChild(renderToggle(item));"
        in page
    )
    assert '"aria-expanded": collapsed ? "false" : "true"' in page
    assert 'id="view-bar"' in page and "pathTo(state.graph, view.focus)" in page


def test_selecting_a_hidden_node_reveals_it_and_a_reload_keeps_the_view() -> None:
    page = viewer_html()
    assert "function select(id) {\n  reveal(id);" in page
    assert "collapsed: new Set([...view.collapsed].filter(kept))" in page


def test_the_viewer_lays_out_layers_without_crossing_back_through_nodes() -> None:
    page = viewer_html()
    assert "function layoutComponent(ids, edges, rank, first)" in page
    assert "if (state.get(next) === 1) reversed.add(" in page
    assert "function orderLayers(layers, above, below)" in page
    assert '"view.fit": "Fit to width"' in page and '"view.fit": "너비에 맞춤"' in page
    assert 'related ? " related" : " faded"' in page


def test_the_viewer_reorders_layers_until_no_swap_or_move_removes_a_crossing() -> None:
    page = viewer_html()
    assert "function sift(order, above, below)" in page
    assert "function transpose(order, above, below)" in page
    assert "shuffled(layers, i + 1)" in page
    assert "function bendsOf(routes)" in page


def test_the_viewer_routes_edges_in_lanes_with_straight_ends() -> None:
    page = viewer_html()
    assert "function straighten(order, x, width, chains)" in page
    assert "Math.sign(to.y - from.y)" in page
    assert "2 * (EDGE_STUB + EDGE_CORNER) + (lanes[index - 1] + 1) * LANE_GAP" in page


def test_the_viewer_marks_node_kinds_with_icons_and_states_with_badges() -> None:
    page = viewer_html()
    assert "const KIND_GLYPHS = {" in page
    assert "function marksOf(item)" in page
    assert '"entry", "cycle", "callers", "error", "warning", "unresolved", "guarded"' in page
    assert "reachedFrom({ outgoing }, outgoing.get(id), null).has(id)" in page
