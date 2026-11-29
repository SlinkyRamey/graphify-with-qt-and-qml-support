"""Keep saved native resolution authoritative during mixed MATLAB CLI refreshes."""
from __future__ import annotations

from tests.test_matlab_simulink_pipeline import _successful


def _assert_native_call(data):
    """The changed caller keeps its exact unchanged Python declaration target."""
    targets = {node["id"] for node in data["nodes"]
               if node.get("source_file") == "provider.py" and node.get("label") == "helper()"}
    assert len(targets) == 1
    calls = [edge for edge in data.get("links", data.get("edges", []))
             if edge.get("relation") == "calls" and edge.get("source_file") == "caller.py"]
    assert len(calls) == 1 and calls[0]["target"] in targets
    return calls[0]["target"]


def test_req_matlab002_ac01_ac02_incremental_cli_keeps_native_saved_context(tmp_path):
    """An unchanged model cannot erase or replace native context on extract.

    The persisted graph is the context authority. Using the retired context
    variable silently drops the provider after the caller alone changes; a
    successful process exit or retained model facts does not prove that join.
    """
    provider = tmp_path / "provider.py"
    provider.write_text("def helper():\n    return 7\n", encoding="utf-8")
    model = tmp_path / "helper.m"
    model.write_text("function result = helper()\nresult = 9;\nend\n", encoding="utf-8")
    caller = tmp_path / "caller.py"
    caller.write_text("from provider import helper\ndef invoke():\n    return helper()\n", encoding="utf-8")
    original_sources = {path.name: path.read_bytes() for path in (provider, model)}
    cold = _successful(tmp_path, "extract", "--no-cluster")
    target = _assert_native_call(cold)
    model_ids = {node["id"] for node in cold["nodes"] if node.get("source_file") == "helper.m"}
    assert model_ids

    # A native-only edit must borrow its provider from the accepted saved graph.
    caller.write_text("from provider import helper\ndef invoke():\n    return helper() + 1\n", encoding="utf-8")
    refreshed = _successful(tmp_path, "extract", "--no-cluster")
    assert _assert_native_call(refreshed) == target
    assert {node["id"] for node in refreshed["nodes"] if node.get("source_file") == "helper.m"} == model_ids
    assert {path.name: path.read_bytes() for path in (provider, model)} == original_sources
