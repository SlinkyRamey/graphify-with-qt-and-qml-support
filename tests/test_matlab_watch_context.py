"""MATLAB integration retains the current watcher's context and publication owners."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import shutil

import pytest

from graphify.matlab_pipeline import is_model_node
import graphify.watch as watcher
from tests.test_matlab_simulink_pipeline import _archive, _assert_refs, _links, _project


def _published(root):
    return json.loads((root / "graphify-out/graph.json").read_bytes())


def _products(root):
    """Observe completed publication bytes and clocks, not only extraction output."""
    out = root / "graphify-out"
    return {name: ((out / name).read_bytes(), (out / name).stat().st_mtime_ns)
            for name in ("graph.json", "manifest.json", ".graphify_root")}


@pytest.mark.parametrize("copied", [False, True], ids=["same-root", "copied-root"])
def test_req_matlab002_ac01_watch_context_excludes_models_in_caller_frame(
        tmp_path, monkeypatch, copied):
    """A Python-only edit borrows real native records while model facts stay separate."""
    original = tmp_path / "original"
    original.mkdir()
    (original / "provider.py").write_text("def helper():\n    return 7\n", encoding="utf-8")
    (original / "caller.py").write_text(
        "from provider import helper\ndef use():\n    return helper()\n", encoding="utf-8")
    (original / "model.m").write_text("function value = model()\nvalue = 1;\nend\n", encoding="utf-8")
    _archive(original / "Saved.slx", "payload.xml")
    assert watcher._rebuild_code(original, no_cluster=True, acquire_lock=False)
    assert {Path(node["source_file"]).suffix for node in _published(original)["nodes"]
            if is_model_node(node)} == {".m", ".slx"}
    root = tmp_path / "copied" if copied else original
    if copied:
        shutil.copytree(original, root)
        assert Path((root / "graphify-out/.graphify_root").read_text().strip()) == original
    borrowed = []
    real_borrow = watcher._borrow_resolution_context

    def observe(*args, **kwargs):
        result = real_borrow(*args, **kwargs)
        borrowed.append(deepcopy(result))
        return result

    monkeypatch.setattr(watcher, "_borrow_resolution_context", observe)
    caller = root / "caller.py"
    caller.write_text("from provider import helper\ndef use():\n    return helper() + 1\n", encoding="utf-8")
    assert watcher._rebuild_code(root, changed_paths=[caller], no_cluster=True, acquire_lock=False)
    assert len(borrowed) == 1
    nodes, edges = borrowed[0]
    assert nodes and edges
    assert not any(is_model_node(node) or Path(node.get("source_file", "")).suffix in {".m", ".slx"}
                   for node in nodes)
    assert not any(Path(edge.get("source_file", "")).suffix in {".m", ".slx"} for edge in edges)
    provider = next(node for node in nodes if node.get("source_file") == "provider.py"
                    and node.get("label") == "helper()")
    assert provider.get("_callable") is True
    saved = _published(root)
    assert any(edge.get("relation") == "calls" and edge.get("source_file") == "caller.py"
               and edge.get("target") == provider["id"] for edge in _links(saved))
    # Existing no-change handling still reaches the accepted graph safely and
    # retains its completed output exactly after the mixed-language refresh.
    before = _products(root)
    assert watcher._rebuild_code(root, changed_paths=[], no_cluster=True, acquire_lock=False)
    assert _products(root) == before


@pytest.mark.parametrize("retirement", ["delete", "ignore"])
def test_req_matlab002_ac02_ac03_watch_cohort_rejects_retains_and_recovers(tmp_path, retirement):
    """Target-only edits refresh saved references, and corrupt archives never displace them."""
    _project(tmp_path, with_providers=False)
    assert watcher._rebuild_code(tmp_path, no_cluster=True, acquire_lock=False)
    _assert_refs(_published(tmp_path), model_path=None)
    candidate = tmp_path / "providers/Payload.slx"
    _archive(candidate, "payload.xml")
    assert watcher._rebuild_code(tmp_path, changed_paths=[candidate], no_cluster=True, acquire_lock=False)
    _assert_refs(_published(tmp_path), model_path="providers/Payload.slx")
    driver = tmp_path / "Driver.slx"
    original = driver.read_bytes()
    before = _products(tmp_path)
    driver.write_bytes(b"PK\x03\x04incomplete archive")
    assert not watcher._rebuild_code(tmp_path, changed_paths=[driver], no_cluster=True, acquire_lock=False)
    assert _products(tmp_path) == before
    driver.write_bytes(original)
    assert watcher._rebuild_code(tmp_path, changed_paths=[driver], no_cluster=True, acquire_lock=False)
    _assert_refs(_published(tmp_path), model_path="providers/Payload.slx")
    if retirement == "delete":
        candidate.unlink()
        changed = candidate
    else:
        changed = tmp_path / ".graphifyignore"
        changed.write_text("providers/\n", encoding="utf-8")
    assert watcher._rebuild_code(tmp_path, changed_paths=[changed], no_cluster=True, acquire_lock=False)
    final = _published(tmp_path)
    _assert_refs(final, model_path=None)
    assert not any(node.get("source_file") == "providers/Payload.slx" for node in final["nodes"])
