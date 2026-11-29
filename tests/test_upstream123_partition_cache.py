"""REQ-CORE-006-AC04 parallel source topology must invalidate cached partitions."""
from __future__ import annotations

import json

import networkx as nx
import pytest

import graphify.cluster as clustering


def _graph(target, *, reverse=False):
    """Two real source relationships may share endpoints and equal weights."""
    graph = nx.MultiGraph()
    graph.add_nodes_from(reversed("abc") if reverse else "abc")
    for relation in ("contains", "calls"):
        graph.add_edge("a", target, relation=relation, weight=1.0, confidence="EXTRACTED")
    return graph


def _fingerprint(graph):
    return clustering._topology_hash(graph, resolution=1.0, exclude_hubs_percentile=None, ambiguous_scale=0.25)


def test_req_core006_ac04_parallel_cache_recomputes_when_same_size_graph_changes(tmp_path, monkeypatch):
    """Moved parallel links cannot reuse a cached assignment from their old pair."""
    original, changed = _graph("b"), _graph("c")
    assert original.number_of_edges() == changed.number_of_edges() == 2
    first = clustering.cluster(original, cache_dir=tmp_path)
    before = json.loads((tmp_path / ".graphify_partition_cache.json").read_text())
    calls, real = [], clustering._partition

    def record(graph, **kwargs):
        calls.append(set(graph.nodes))
        return real(graph, **kwargs)

    monkeypatch.setattr(clustering, "_partition", record)
    updated = clustering.cluster(changed, cache_dir=tmp_path)
    after = json.loads((tmp_path / ".graphify_partition_cache.json").read_text())
    assert calls and before["topology_hash"] != after["topology_hash"]
    assert updated == clustering.cluster(changed) and updated != first
    calls.clear()
    assert clustering.cluster(changed, cache_dir=tmp_path) == updated and not calls


def test_req_core006_ac04_partition_fingerprint_is_order_independent():
    """Reordering equal source facts keeps the warm cache usable."""
    assert _fingerprint(_graph("b")) == _fingerprint(_graph("b", reverse=True))


@pytest.mark.parametrize("version", ["v1", "v2"])
def test_req_core006_ac04_partition_cache_version_rejects_stale_fingerprints(tmp_path, version):
    """An older hash can never establish acceptance of a different cache format."""
    graph = _graph("b")
    current = _fingerprint(graph)
    path = tmp_path / ".graphify_partition_cache.json"
    path.write_text(json.dumps({"topology_hash": version + current[current.index(":"):],
                                "communities": {"0": ["a", "b", "c"]}}))
    saved = clustering._load_cached_partition(path, current)
    assert (saved is None) == (not current.startswith(version + ":"))
