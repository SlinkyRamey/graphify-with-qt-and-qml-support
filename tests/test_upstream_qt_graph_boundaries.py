"""Upstream graph repairs retain strict source transport and Qt publication."""

from copy import deepcopy
import json
from pathlib import Path

import pytest

import graphify.watch as watch
from graphify.build import build_from_json
from graphify.export import to_json
from tests.source_observation_helpers import produce


@pytest.mark.parametrize("damage", ["node-id", "directed", "multigraph", "links-alias"])
def test_req_qml022_ac06_source_transport_rejects_before_field_repair(tmp_path, damage):
    """Generic malformed-field recovery cannot normalize invalid promised source facts."""
    graph = build_from_json(produce(tmp_path), root=tmp_path)
    output = tmp_path / "accepted.json"
    assert to_json(graph, {}, str(output))
    accepted = output.read_bytes()
    payload = json.loads(accepted)
    if damage == "node-id":
        payload["nodes"][0]["id"] = True
    elif damage == "directed":
        payload["directed"] = 1
    elif damage == "multigraph":
        payload["multigraph"] = 0
    else:
        payload["edges"] = []
    before = deepcopy(payload)
    with pytest.raises(ValueError, match="SOURCE_RELATIONSHIPS_INVALID"):
        build_from_json(payload, root=tmp_path)
    assert payload == before
    assert output.read_bytes() == accepted


@pytest.mark.parametrize("incremental", [False, True], ids=["full", "incremental"])
def test_req_qml018_ac06_missing_qml_report_restoration_rolls_back_then_recovers(
    tmp_path, monkeypatch, incremental
):
    """A report replacement fault retains the accepted graph, manifest and Qt context."""
    source = tmp_path / "Main.qml"
    source.write_text(
        "import QtQml\nQtObject { id: root; property int value: 1; property int observed: value }",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    assert watch._rebuild_code(tmp_path, acquire_lock=False)
    out = tmp_path / "graphify-out"
    report = out / "GRAPH_REPORT.md"
    original_report = report.read_bytes()
    report.unlink()
    retained = {name: (out / name).read_bytes() for name in (
        "graph.json", "manifest.json", ".qt_analysis.json", ".graphify_root",
    )}
    graph_mtime = (out / "graph.json").stat().st_mtime_ns
    original_replace = watch.os_replace_with_fallback
    rejected = []

    def fail_report(candidate, destination):
        if Path(destination).name == report.name:
            rejected.append(Path(candidate).name)
            raise OSError("injected report publication failure")
        return original_replace(candidate, destination)

    with monkeypatch.context() as scoped:
        scoped.setattr(watch, "os_replace_with_fallback", fail_report)
        assert not watch._rebuild_code(tmp_path, acquire_lock=False, incremental=incremental)
    assert rejected == [report.name]
    assert not report.exists()
    assert {name: (out / name).read_bytes() for name in retained} == retained
    assert (out / "graph.json").stat().st_mtime_ns == graph_mtime

    assert watch._rebuild_code(tmp_path, acquire_lock=False, incremental=incremental)
    assert report.read_bytes() == original_report
    assert {name: (out / name).read_bytes() for name in retained} == retained
    assert (out / "graph.json").stat().st_mtime_ns == graph_mtime
    report_mtime = report.stat().st_mtime_ns
    assert watch._rebuild_code(tmp_path, acquire_lock=False, incremental=incremental)
    assert report.stat().st_mtime_ns == report_mtime
