"""REQ-CORE-006-AC04: parser admission retains the established error envelope."""
from __future__ import annotations

import pytest

from graphify.extract import _CPP_CONFIG
import graphify.extractors.engine as engine


@pytest.mark.parametrize("message", ["grammar missing", ""])
def test_parser_error_is_preserved_before_read_or_parse(tmp_path, monkeypatch, message):
    """An unavailable grammar returns its original failure without touching the source."""
    monkeypatch.setattr(engine, "_get_parser", lambda *_: (None, message))
    assert engine._extract_generic(tmp_path / "missing.cpp", _CPP_CONFIG) == {
        "nodes": [], "edges": [], "error": message}


def test_absent_parser_has_bounded_failure_before_source_read(tmp_path, monkeypatch):
    """A broken parser-provider pair cannot become an attribute error during initial or repeated parse."""
    monkeypatch.setattr(engine, "_get_parser", lambda *_: (None, None))
    assert engine._extract_generic(tmp_path / "missing.cpp", _CPP_CONFIG) == {
        "nodes": [], "edges": [], "error": "Parser unavailable for tree_sitter_cpp"}
