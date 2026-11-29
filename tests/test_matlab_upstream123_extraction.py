"""Compose source-owned model cache keys with upstream Astro refresh policy."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile

import pytest

import graphify.extract as extraction


def _model(path: Path) -> Path:
    """Write a small saved model; no model code or native runtime is executed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w") as archive:
        archive.writestr(
            "_rels/.rels",
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="diagram" Target="/simulink/blockdiagram.xml" '
            'Type="http://schemas.mathworks.com/simulink/2010/relationships/blockDiagram"/>'
            "</Relationships>",
        )
        archive.writestr(
            "simulink/blockdiagram.xml",
            '<ModelInformation><Model><System><Block BlockType="Inport" '
            'Name="Input" SID="1"/></System></Model></ModelInformation>',
        )
    return path


def _run(paths: list[Path], root: Path, mode: str, *, refresh: bool = False) -> dict:
    if mode == "facade":
        return extraction.extract(
            paths, root=root, cache_root=root, parallel=False,
            refresh_astro_cache=refresh,
        )
    # This is the actual pool worker entry point. Its caller normally performs
    # the final assembly; retain the raw producer facts for this cache check.
    results = [
        extraction._extract_single_file(
            (index, str(path), str(root), str(root)),
            refresh_astro_cache=refresh,
        )[1]
        for index, path in enumerate(paths)
    ]
    assert all(not result.get("error") for result in results)
    return {
        key: [record for result in results for record in result.get(key, ())]
        for key in ("nodes", "edges")
    }


def _facts(result: dict, root: Path) -> dict:
    # Raw workers may return reanchored cached paths; compare their logical
    # source owner without dropping IDs, locations, metadata or relationships.
    projection = deepcopy({key: result[key] for key in ("nodes", "edges")})
    for record in [*projection["nodes"], *projection["edges"]]:
        owner = record.get("source_file")
        if owner:
            path = Path(owner)
            record["source_file"] = path.relative_to(root).as_posix() if path.is_absolute() else path.as_posix()
    return projection


def _count_dispatches(monkeypatch) -> list[Path]:
    dispatches: list[Path] = []
    actual = extraction._safe_extract_with_xaml_root

    def record(extractor, path, root, **options):
        dispatches.append(path)
        return actual(extractor, path, root, **options)

    monkeypatch.setattr(extraction, "_safe_extract_with_xaml_root", record)
    return dispatches


@pytest.mark.parametrize("mode", ["facade", "worker"])
def test_req_matlab002_ac02_same_byte_model_owners_are_real_cache_hits(tmp_path, monkeypatch, mode):
    """Model path salts survive both cache readers without hiding re-extraction."""
    pytest.importorskip("tree_sitter_language_pack")
    paths = []
    for directory in ("first", "second"):
        source = tmp_path / directory / "compute.m"
        source.parent.mkdir(parents=True)
        source.write_text("function y = compute(x)\ny = x;\nend\n", encoding="utf-8")
        paths.extend((source, _model(source.with_suffix(".slx"))))
    # Copy the archive bytes too: only the admitted owner may distinguish them.
    paths[3].write_bytes(paths[1].read_bytes())
    cold = _facts(_run(paths, tmp_path, mode), tmp_path)
    dispatches = _count_dispatches(monkeypatch)
    warm = _facts(_run(paths, tmp_path, mode), tmp_path)
    assert dispatches == [], "unchanged model inputs must be actual AST cache hits"
    assert warm == cold
    assert len({node["id"] for node in warm["nodes"]}) == len(warm["nodes"])
    assert {node["source_file"] for node in warm["nodes"]} == {
        path.relative_to(tmp_path).as_posix() for path in paths
    }
    assert all(node.get("_origin") == "ast" for node in warm["nodes"])


@pytest.mark.parametrize("mode", ["facade", "worker"])
def test_req_core006_ac04_astro_refresh_preserves_warm_model_hits(tmp_path, monkeypatch, mode):
    """A dependency refresh reparses Astro only and publishes its reusable entry."""
    astro = tmp_path / "Page.astro"
    astro.write_text("---\nconst value = 42;\n---\n<p>{value}</p>\n", encoding="utf-8")
    native = tmp_path / "keep.py"
    native.write_text("def retained():\n    return 1\n", encoding="utf-8")
    paths = [astro, _model(tmp_path / "Component.slx"), native]
    cold = _facts(_run(paths, tmp_path, mode), tmp_path)
    dispatches = _count_dispatches(monkeypatch)
    assert _facts(_run(paths, tmp_path, mode), tmp_path) == cold
    assert dispatches == []
    refreshed = _facts(_run(paths, tmp_path, mode, refresh=True), tmp_path)
    assert dispatches == [astro]
    assert refreshed == cold
    dispatches.clear()
    assert _facts(_run(paths, tmp_path, mode), tmp_path) == cold
    assert dispatches == [], "the refreshed Astro AST entry must be reusable"
