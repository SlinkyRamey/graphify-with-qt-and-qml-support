"""Raw publication keeps ordinary language admission and malformed legacy handling."""
from __future__ import annotations

import copy

import pytest

from graphify.build import build_from_json, finalize_raw_graph_endpoints


@pytest.mark.parametrize(("source", "target", "relation", "confidence", "accepted"), [
    ("view.mjs", "data.sql", "imports_from", "EXTRACTED", False),
    ("app.py", "types.java", "references", "EXTRACTED", False),
    ("app.py", "service.ts", "calls", "INFERRED", False),
    ("app.py", "service.ts", "calls", "EXTRACTED", True),
    ("app.mjs", "service.ts", "imports_from", "EXTRACTED", True),
    ("section.liquid", "asset.css", "references", "EXTRACTED", True),
])
def test_req_qml010_ac03_raw_and_ordinary_keep_the_same_owned_language_policy(
        source, target, relation, confidence, accepted):
    """Declared endpoints alone grant no new language-family exception to raw output."""
    data = {
        "nodes": [{"id": "left", "label": source, "source_file": source, "file_type": "code"},
                  {"id": "right", "label": target, "source_file": target, "file_type": "code"}],
        "edges": [{"source": "left", "target": "right", "relation": relation,
                   "confidence": confidence, "context": "import", "source_file": source}],
    }
    ordinary = build_from_json(copy.deepcopy(data), directed=True)
    finalize_raw_graph_endpoints(data)
    assert ordinary.has_edge("left", "right") is accepted
    assert bool(data["edges"]) is accepted
    assert {node["id"] for node in data["nodes"]} == {"left", "right"}
    assert ordinary.number_of_nodes() == 2


def test_req_qml010_ac03_raw_missing_id_does_not_change_legacy_node_handling():
    """Malformed unrelated records and numeric legacy IDs retain their prior handling."""
    nodes = [{"label": "no identity"}, {"id": 7, "label": "legacy numeric identity"}]
    data = {"nodes": copy.deepcopy(nodes), "edges": []}
    finalize_raw_graph_endpoints(data)
    assert data == {"nodes": nodes, "edges": []}
    finalize_raw_graph_endpoints(data)
    assert data == {"nodes": nodes, "edges": []}
