"""Retire shared-.m routing facts without invalidating unrelated producers."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import graphify.cache as cache
import graphify.matlab_pipeline as models
from graphify.extractors.matlab import extract_matlab
from graphify.qt_incremental import QT_POLICY_VERSION
from graphify.rcfile import cache_salt
from tests.test_matlab_upstream123_extraction import _count_dispatches, _facts, _run


def _current_salt(path: Path, root: Path) -> str:
    salt = models.model_cache_salt(path, root)
    assert isinstance(salt, str)
    return salt


def _previous_salt(path: Path, root: Path) -> str:
    values = json.loads(_current_salt(path, root))
    values[0] = "matlab-simulink-3"
    return json.dumps(values)


def _entry(path: Path, root: Path, salt: str) -> Path:
    # Derive the exact owned destination used by save_cached, including the
    # current grammar/schema namespace and the content-plus-policy salt.
    key = cache._salted_key(cache.file_hash(path, root, include_frontmatter=True), salt)
    return cache._cache_entry_path(root, "ast", key, for_write=True)


@pytest.mark.parametrize("mode", ["facade", "worker"])
@pytest.mark.parametrize("language", ["objc", "matlab"])
def test_req_matlab001_ac01_002_ac02_previous_m3_facts_retire(tmp_path, monkeypatch, mode, language):
    """Same-version cached misrouting cannot bypass either current producer."""
    pytest.importorskip("tree_sitter_language_pack")
    monkeypatch.setattr(cache, "_EXTRACTOR_VERSION", "0.9.123")
    source = tmp_path / "Sample.m"
    body = (
        "typedef int Number; @interface Root\n- (Number)read;\n@end\n"
        if language == "objc" else "function y = compute(x)\ny = x;\nend\n"
    )
    source.write_text(body, encoding="utf-8")
    old_salt = _previous_salt(source, tmp_path)
    cache.save_cached(source, {
        "nodes": [{"id": "retired-m3", "label": "wrong producer", "source_file": str(source)}],
        "edges": [],
    }, root=tmp_path, salt=old_salt)
    previous = _entry(source, tmp_path, old_salt)
    old_bytes = previous.read_bytes()
    current_salt = _current_salt(source, tmp_path)
    assert cache.load_cached(source, root=tmp_path, salt=current_salt) is None
    assert json.loads(current_salt)[0] == "matlab-simulink-4"
    assert cache.cache_dir(tmp_path).name.startswith("v0.9.123-s61-")
    cold = _facts(_run([source], tmp_path, mode), tmp_path)
    assert all(node["id"] != "retired-m3" for node in cold["nodes"])
    if language == "objc":
        assert "Root" in {node["label"] for node in cold["nodes"]}
        assert any("read" in node["label"] for node in cold["nodes"])
        assert not any(node.get("metadata", {}).get("language") == "matlab" for node in cold["nodes"])
    else:
        functions = [node for node in cold["nodes"]
                     if node.get("metadata", {}).get("kind") == "matlab_function"]
        assert [node["metadata"]["matlab_name"] for node in functions] == ["compute"]
    dispatches = _count_dispatches(monkeypatch)
    warm = _facts(_run([source], tmp_path, mode), tmp_path)
    assert dispatches == [], "the accepted producer must be a genuine current-key cache hit"
    assert warm == cold
    assert previous.read_bytes() == old_bytes
    assert _entry(source, tmp_path, current_salt).is_file()


def test_req_matlab002_ac03_current_m4_cache_failure_retains_and_recovers(tmp_path, monkeypatch):
    """A real new-key replace failure preserves prior entries and retries safely."""
    pytest.importorskip("tree_sitter_language_pack")
    monkeypatch.setattr(cache, "_EXTRACTOR_VERSION", "0.9.123")
    source = tmp_path / "Work.m"
    source.write_text("function y = first()\ny = 1;\nend\n", encoding="utf-8")
    accepted = extract_matlab(source, root=tmp_path)
    assert not accepted.get("error")
    current_salt = _current_salt(source, tmp_path)
    assert json.loads(current_salt)[0] == "matlab-simulink-4"
    old_salt = _previous_salt(source, tmp_path)
    cache.save_cached(source, accepted, root=tmp_path, salt=current_salt)
    cache.save_cached(source, accepted, root=tmp_path, salt=old_salt)
    preserved_paths = {_entry(source, tmp_path, salt) for salt in (current_salt, old_salt)}
    note = tmp_path / "notes.md"
    note.write_text("# Preserve semantic evidence\n", encoding="utf-8")
    cache.save_cached(note, {"nodes": [{"id": "semantic", "source_file": str(note)}]},
                      root=tmp_path, kind="semantic")
    preserved_paths.update(cache.cache_dir(tmp_path, "semantic").rglob("*.json"))
    preserved = {path: path.read_bytes() for path in preserved_paths}

    # Same-size source changes still require the current policy's new content
    # key. The fault must hit that destination, not an old namespace selector.
    source.write_text("function y = other()\ny = 1;\nend\n", encoding="utf-8")
    updated = extract_matlab(source, root=tmp_path)
    assert not updated.get("error")
    target = _entry(source, tmp_path, current_salt)
    assert target not in preserved and not target.exists()
    actual_replace = cache._os_replace_with_fallback
    hits = []

    def reject_current(temporary, destination):
        if str(destination) == cache._os_long_path(target):
            hits.append(str(destination))
            raise PermissionError("injected current .m cache replacement failure")
        return actual_replace(temporary, destination)

    with monkeypatch.context() as failure:
        failure.setattr(cache, "_os_replace_with_fallback", reject_current)
        with pytest.raises(PermissionError, match="current .m cache replacement"):
            cache.save_cached(source, updated, root=tmp_path, salt=current_salt)
    assert hits == [cache._os_long_path(target)]
    assert not target.exists()
    assert not list(target.parent.glob(f"{target.stem}.*.tmp"))
    assert {path: path.read_bytes() for path in preserved} == preserved
    assert cache.load_cached(source, root=tmp_path, salt=current_salt) is None
    cache.save_cached(source, updated, root=tmp_path, salt=current_salt)
    recovered = cache.load_cached(source, root=tmp_path, salt=current_salt)
    assert recovered and any(node.get("metadata", {}).get("matlab_name") == "other"
                             for node in recovered["nodes"])
    restored_bytes = target.read_bytes()
    cache.save_cached(source, updated, root=tmp_path, salt=current_salt)
    assert target.read_bytes() == restored_bytes
    assert cache.load_cached(source, root=tmp_path, salt=current_salt) == recovered
    assert {path: path.read_bytes() for path in preserved} == preserved


def test_req_core006_ac04_m4_policy_keeps_other_cache_contracts(tmp_path):
    """The shared .m decision changes neither Simulink nor generic namespaces."""
    assert json.loads(_current_salt(tmp_path / "Demo.slx", tmp_path))[0] == "matlab-simulink-1"
    for name in ("main.py", "native.mm", "native.cpp"):
        source = tmp_path / name
        assert models.model_cache_salt(source, tmp_path) == cache_salt(source)
    assert cache._AST_CACHE_SCHEMA == 61
    assert QT_POLICY_VERSION == 35
