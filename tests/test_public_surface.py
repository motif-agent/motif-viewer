import importlib

import pytest

PUBLIC_SURFACE = {
    "motif.viewer": {
        "ManifestError",
        "NodeKind",
        "NodeMark",
        "agent",
        "build_manifest",
        "mark_of",
        "model",
        "step",
        "tool",
        "viewer_html",
    },
    "motif.viewer.analysis": {
        "Certainty",
        "FunctionNode",
        "conditional_calls",
        "definition_of",
        "display_path",
        "dotted_path",
        "find_function",
        "interface_of",
        "is_local",
        "resolve",
    },
    "motif.viewer.diff": {"COMMENT_MARKER", "ManifestDiff", "diff_manifests"},
    "motif.viewer.loader": {"ReferenceLoadError", "load_reference"},
    "motif.viewer.mermaid": {"mermaid_of"},
    "motif.viewer.schema": {
        "AGENT_INPUT_FIELDS",
        "LEVEL_RANK",
        "MANIFEST_SCHEMA_VERSION",
        "NODE_FIELDS",
        "RUN_RESPONSE_FIELDS",
        "RUN_STATUSES",
        "UNRESOLVED_TARGET_PREFIX",
        "Diagnostic",
        "ManifestError",
        "RunContractError",
        "node_record",
        "strengthen_edge",
        "validate_manifest",
        "validate_run_request",
        "validate_run_response",
    },
    "motif.viewer.server": {
        "LOOPBACK_NAMES",
        "RUN_TOKEN_HEADER",
        "ManifestSource",
        "RunCommand",
        "make_server",
        "manifest_command",
        "viewer_url",
    },
}


@pytest.mark.parametrize("module_name", sorted(PUBLIC_SURFACE))
def test_the_published_names_are_fixed(module_name: str) -> None:
    module = importlib.import_module(module_name)
    assert set(module.__all__) == PUBLIC_SURFACE[module_name]
    assert all(hasattr(module, name) for name in module.__all__)
