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
    "motif.viewer.loader": {"ReferenceLoadError", "load_reference"},
    "motif.viewer.schema": {
        "LEVEL_RANK",
        "MANIFEST_SCHEMA_VERSION",
        "NODE_FIELDS",
        "UNRESOLVED_TARGET_PREFIX",
        "Diagnostic",
        "ManifestError",
        "node_record",
        "strengthen_edge",
        "validate_manifest",
    },
}


@pytest.mark.parametrize("module_name", sorted(PUBLIC_SURFACE))
def test_the_published_names_are_fixed(module_name: str) -> None:
    module = importlib.import_module(module_name)
    assert set(module.__all__) == PUBLIC_SURFACE[module_name]
    assert all(hasattr(module, name) for name in module.__all__)
