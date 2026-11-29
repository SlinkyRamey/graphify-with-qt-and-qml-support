"""Combined upstream/fork cache epochs retire both incompatible raw histories."""
from __future__ import annotations

import pytest

import graphify.cache as cache
import graphify.extract as extraction
from graphify.build import build_from_json
from tests.test_qt_final_incremental_parity import normalized
from tests.test_qt_upstream094_cache_contract import cache_profile
from tests.test_upstream_qt_cache_integration import (
    assert_semantic_preserved,
    python_source,
    semantic_entry,
)


@pytest.mark.parametrize("predecessor", [47, 59, 60])
def test_req_qml003_ac04_qml018_ac05_both_upstream123_parents_retire(
        tmp_path, monkeypatch, cache_profile, predecessor):
    """Same-version parent writes miss, refresh and warm-hit without semantic loss."""
    # Keep the version equal across the old and accepted producer so the test
    # proves schema retirement rather than receiving an incidental version miss.
    monkeypatch.setattr(cache, "_EXTRACTOR_VERSION", "0.9.123")
    source = python_source(tmp_path)
    semantic = semantic_entry(tmp_path, legacy_flat=predecessor == 47)
    with monkeypatch.context() as old:
        old.setattr(cache, "_AST_CACHE_SCHEMA", predecessor)
        cache.save_cached(source, {
            "nodes": [{"id": "retired", "label": "stale", "source_file": str(source)}],
            "edges": [], "raw_calls": [{"caller_nid": "retired", "callee": "get"}],
        }, root=tmp_path)
        prior_directory = cache.cache_dir(tmp_path)
        assert list(prior_directory.glob("*.json"))
    assert cache._AST_CACHE_SCHEMA == 61
    assert cache.load_cached(source, root=tmp_path) is None
    assert not prior_directory.exists()
    cold = extraction.extract([source], root=tmp_path, cache_root=tmp_path, parallel=False)
    current = cache.load_cached(source, root=tmp_path)
    assert current and current["raw_calls"]
    assert cache.cache_dir(tmp_path).name == f"v0.9.123-s61-g{cache._grammar_fingerprint()}"
    warm = extraction.extract([source], root=tmp_path, cache_root=tmp_path, parallel=False)
    assert normalized(build_from_json(cold, directed=True, root=tmp_path)) == normalized(
        build_from_json(warm, directed=True, root=tmp_path))
    assert not any(node.get("id") == "retired" for node in warm["nodes"])
    assert_semantic_preserved(tmp_path, semantic)
