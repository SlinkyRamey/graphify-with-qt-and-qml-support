"""REQ-CORE-006-AC04: cache-key bytes cannot outlive their source snapshot."""
from __future__ import annotations

import hashlib
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest

from graphify.cache import file_hash
from graphify.extract import extract_cpp
from graphify.extractors.base import _read_source_bytes
from graphify.paths import stash_preread_bytes, take_preread_bytes


def test_unchanged_hash_snapshot_supplies_exact_bytes_once_without_second_read(tmp_path, monkeypatch):
    """A successful cold handoff preserves the salted hash and avoids a second file read."""
    source = tmp_path / "source.cpp"
    raw = b"// caf\xc3\xa9\r\nstruct Source {};\r\n"
    source.write_bytes(raw)
    digest = file_hash(source, tmp_path, cache_root=tmp_path / "cache")
    assert digest == hashlib.sha256(raw + b"\x00source.cpp").hexdigest()
    original = Path.read_bytes

    def reject_second_read(path):
        if path == source:
            raise AssertionError("unchanged hash snapshot should supply the parse read")
        return original(path)

    monkeypatch.setattr(Path, "read_bytes", reject_second_read)
    assert _read_source_bytes(source) == raw
    assert take_preread_bytes(source) is None


@pytest.mark.parametrize("replacement", [b"struct Fresh {};\n", b"struct LongerFresh {};\n"])
def test_rewritten_source_rejects_hash_handoff_and_extracts_current_bytes(tmp_path, replacement):
    """Same-length edits and resized files must replace cached source, even before its first take."""
    source = tmp_path / "source.cpp"
    source.write_bytes(b"struct Stale {};\n")
    file_hash(source, tmp_path, cache_root=tmp_path / "cache")
    previous = source.stat()
    source.write_bytes(replacement)
    os.utime(source, ns=(previous.st_atime_ns, previous.st_mtime_ns + 1_000_000_000))
    result = extract_cpp(source)
    labels = {node["label"] for node in result["nodes"]}
    assert ("Fresh" if b"struct Fresh" in replacement else "LongerFresh") in labels
    assert "Stale" not in labels
    assert take_preread_bytes(source) is None


def test_hash_read_mutation_cannot_pair_old_bytes_with_later_file_identity(tmp_path, monkeypatch):
    """A file changed inside the hash read keeps its earlier identity and fails handoff freshness."""
    source = tmp_path / "source.cpp"
    old, fresh = b"struct Stale {};\n", b"struct Fresh {};\n"
    source.write_bytes(old)
    previous = source.stat()
    original = Path.read_bytes

    def change_after_read(path):
        raw = original(path)
        if path.name == source.name and path.samefile(source) and raw == old:
            source.write_bytes(fresh)
            os.utime(source, ns=(previous.st_atime_ns, previous.st_mtime_ns + 1_000_000_000))
        return raw

    with monkeypatch.context() as context:
        context.setattr(Path, "read_bytes", change_after_read)
        assert file_hash(source, tmp_path, cache_root=tmp_path / "cache") == hashlib.sha256(
            old + b"\x00source.cpp").hexdigest()
    assert _read_source_bytes(source) == fresh
    assert take_preread_bytes(source) is None


@pytest.mark.parametrize("action", ["missing", "other-path", "unproved"])
def test_rejected_handoff_clears_snapshot_and_preserves_file_read_failure(tmp_path, action):
    """A missing file still raises, and an unrelated or unproved read never lends old source bytes."""
    source = tmp_path / "source.cpp"
    raw = b"struct Source {};\n"
    source.write_bytes(raw)
    stash_preread_bytes(source, raw, source_stat=source.stat())
    if action == "missing":
        source.unlink()
        with pytest.raises(FileNotFoundError):
            _read_source_bytes(source)
    elif action == "other-path":
        assert take_preread_bytes(tmp_path / "other.cpp") is None
    else:
        stash_preread_bytes(source, raw)
    assert take_preread_bytes(source) is None


def test_preread_hash_handoff_is_context_local(tmp_path):
    """Simultaneous worker threads each receive only their own admitted read."""
    barrier = Barrier(2)
    paths = [tmp_path / "first.cpp", tmp_path / "second.cpp"]
    for index, source in enumerate(paths):
        source.write_bytes(f"struct Source{index} {{}};".encode())

    def read(source):
        raw = source.read_bytes()
        stash_preread_bytes(source, raw, source_stat=source.stat())
        barrier.wait(timeout=10)
        return take_preread_bytes(source), raw

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert all(actual == expected for actual, expected in pool.map(read, paths))
    assert all(take_preread_bytes(source) is None for source in paths)
