"""REQ-CORE-005-AC01/02: persisted Kotlin callable packages survive caller-only extraction."""
from __future__ import annotations

from copy import deepcopy
import json

import pytest

from graphify.build import build_from_json
from graphify.export import to_json
from graphify.extract import extract


def _persisted_providers(root):
    """Two real top-level functions require the caller's explicit package import."""
    providers = []
    for package in ("a", "b"):
        path = root / package / "Helpers.kt"
        path.parent.mkdir()
        path.write_text(f"package {package}\nfun helper(): Int = 1\n", encoding="utf-8")
        providers.append(path)
    caller = root / "Use.kt"
    caller.write_text("package app\nimport b.helper\nfun use(): Int = helper()\n", encoding="utf-8")
    full = extract([*providers, caller], root=root, cache_root=root / "cache", parallel=False)
    saved = root / "accepted.json"
    assert to_json(build_from_json(full, root=root), {}, str(saved), force=True)
    data = json.loads(saved.read_text(encoding="utf-8"))
    nodes = [node for node in data["nodes"] if node.get("source_file") != "Use.kt"]
    edges = [edge for edge in data["links"] if edge.get("source_file") != "Use.kt"]
    targets = {node["source_file"]: node["id"] for node in nodes if node.get("label") == "helper()"}
    assert set(targets) == {"a/Helpers.kt", "b/Helpers.kt"}
    return caller, full, nodes, edges, targets


def _dependencies(result):
    return {(edge["source"], edge["target"], edge["relation"]) for edge in result["edges"]
            if edge.get("source_file") == "Use.kt" and edge.get("relation") in {"imports", "calls"}}


@pytest.mark.parametrize("warm", [False, True], ids=["cold-caller", "warm-caller"])
@pytest.mark.parametrize("reverse", [False, True], ids=["source-order", "reversed-context"])
def test_req_core005_ac01_kotlin_top_level_callables_retain_fqn_from_persisted_context(tmp_path, warm, reverse):
    """The public persisted graph supplies the same imported function to a caller-only scan."""
    caller, full, nodes, edges, targets = _persisted_providers(tmp_path)
    before = deepcopy((nodes, edges))
    if reverse:
        nodes.reverse()
        edges.reverse()
        before = deepcopy((nodes, edges))
    cache = tmp_path / ("cache" if warm else "cold-cache")
    partial = extract([caller], root=tmp_path, cache_root=cache, parallel=False,
                      resolution_context_nodes=nodes, resolution_context_edges=edges)
    assert _dependencies(partial) == _dependencies(full)
    assert {target for _, target, _ in _dependencies(partial)} == {targets["b/Helpers.kt"]}
    assert {relation for _, _, relation in _dependencies(partial)} == {"imports", "calls"}
    assert (nodes, edges) == before


@pytest.mark.parametrize("corruption", ["missing-package", "malformed-package", "unmarked-callable", "class-role"])
def test_req_core005_ac02_kotlin_callable_context_needs_its_own_source_role(tmp_path, corruption):
    """Unproven callable metadata cannot restore a competing class or package identity."""
    caller, _, nodes, edges, targets = _persisted_providers(tmp_path)
    provider = next(node for node in nodes if node["id"] == targets["b/Helpers.kt"])
    if corruption == "missing-package":
        provider["metadata"].pop("namespace")
    elif corruption == "malformed-package":
        provider["metadata"]["namespace"] = {"namespace": "b"}
    elif corruption == "unmarked-callable":
        provider["_callable"] = False
    else:
        provider["_callable_class"] = True
    partial = extract([caller], root=tmp_path, cache_root=tmp_path / "cache", parallel=False,
                      resolution_context_nodes=nodes, resolution_context_edges=edges)
    assert not any(target in targets.values() for _, target, _ in _dependencies(partial))
