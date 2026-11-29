"""Retain native Objective-C admission without borrowing inert MATLAB markers."""
from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

import graphify.extract as extraction


def _facade(root, body):
    """Use the real shared-suffix dispatch, producer, cache and facade boundary."""
    source = root / "Shared.m"
    source.write_bytes(body)
    result = extraction.extract([source], root=root, cache_root=root / "cache", parallel=False)
    return source, result


@pytest.mark.parametrize("prefix", [
    "typedef int Number; ",
    "__attribute__((objc_root_class)) ",
    "NS_ASSUME_NONNULL_BEGIN ",
    "typedef int Number; /* declaration note */ ",
    "int odd(int x) { return x % 2; } ",
], ids=["typedef", "attribute", "nonnull", "inline-comment", "modulo"])
@pytest.mark.parametrize("newline", ["\n", "\r\n"], ids=["lf", "crlf"])
def test_req_matlab001_ac01_native_declarations_after_prefix_reach_facade(tmp_path, prefix, newline):
    """Valid declarations keep their native class/method facts cold and warm."""
    body = prefix + "@interface Root\n- (int)read;\n@end\n"
    source, cold = _facade(tmp_path, body.replace("\n", newline).encode())
    direct = extraction.extract_objc(source)
    expected = {(node["label"], node["source_location"]) for node in direct["nodes"]
                if node["label"] in {"Root", "-read"}}
    assert not direct.get("error") and expected == {("Root", "L1"), ("-read", "L2")}
    assert not cold["failed_sources"] and not cold.get("diagnostics")
    assert extraction._get_extractor(source) is extraction.extract_objc
    for result in (cold, extraction.extract(
            [source], root=tmp_path, cache_root=tmp_path / "cache", parallel=False)):
        assert not result["failed_sources"]
        assert {(node["label"], node["source_location"]) for node in result["nodes"]
                if node["label"] in {"Root", "-read"}} == expected
        assert not any(node.get("metadata", {}).get("language") == "matlab" for node in result["nodes"])


@pytest.mark.parametrize("body", [
    "text = '@interface Ghost';\nvalue = 1;\n",
    'text = "@implementation Ghost";\nvalue = 1;\n',
    "text = 'it''s @protocol Ghost';\nvalue = 1;\n",
    "% @interface Ghost\nvalue = 1;\n",
    "%{\n@interface Ghost\n%}\nvalue = 1;\n",
    "value = 1; % @implementation Ghost\n",
    "f = @interface\nvalue = 1;\n",
    "f = @protocol;\nvalue = 1;\n",
    "f = @implementation;\nvalue = 1;\n",
    "value = 1'; text = '@interface Ghost';\n",
    "!echo @interface Ghost\nvalue = 1;\n",
], ids=["single-string", "double-string", "doubled-quote", "line-comment", "block-comment",
        "inline-comment", "interface-handle", "protocol-handle", "implementation-handle",
        "transpose-string", "shell-directive"])
def test_req_matlab001_ac01_ac02_inert_markers_keep_matlab_facts(tmp_path, body):
    """Visible-looking text and function handles cannot select the native parser."""
    source, result = _facade(tmp_path, body.encode())
    assert not result["failed_sources"] and not result.get("diagnostics")
    assert extraction._get_extractor(source) is extraction.extract_matlab
    assert any(node.get("metadata", {}).get("kind") == "matlab_file" for node in result["nodes"])
    assert not any(node.get("label") == "Ghost" for node in result["nodes"])


@pytest.mark.parametrize("body", ["#define DOC @interface Ghost\n", "#warning @implementation Ghost\n"])
def test_req_matlab001_ac01_inert_preprocessor_payload_cannot_invent_native_class(tmp_path, body):
    """An unsupported nonimport directive remains rejected without a class fact."""
    source, result = _facade(tmp_path, body.encode())
    assert extraction._get_extractor(source) is extraction.extract_matlab
    assert not any(node.get("label") == "Ghost" for node in result["nodes"])
    assert not result["nodes"] and not result["edges"]
    assert any(row.get("code") == "MATLAB_UNSUPPORTED" for row in result.get("diagnostics", []))


@pytest.mark.parametrize("body", [
    '#import "Root.h"\nint value;\n',
    "int value; @import Foundation;\n",
    "id object(void) { return @protocol(Root); }\n",
], ids=["import-directive", "module-import", "protocol-expression"])
def test_req_matlab001_ac01_native_import_and_protocol_expressions_remain_admitted(tmp_path, body):
    """Native marker mechanisms remain admitted even without a class declaration."""
    source, result = _facade(tmp_path, body.encode())
    assert extraction._get_extractor(source) is extraction.extract_objc
    assert not result["failed_sources"] and not result.get("diagnostics")
    assert result["nodes"]
    assert not any(node.get("metadata", {}).get("language") == "matlab" for node in result["nodes"])


@pytest.mark.parametrize("body", [
    "int odd(int x) { return x % 2; } @interface Root\n- (int)read;\n",
    "int odd(int x) { return x % 2; }\n",
    "// comment continued \\\n@interface Ghost\n@end\n",
], ids=["partial-native", "no-native-node", "continued-comment"])
def test_req_matlab001_ac01_inconclusive_native_prefix_cannot_lend_authority(tmp_path, body):
    """Partial syntax, a clean generic C tree and continued comments prove no ObjC declaration."""
    source, result = _facade(tmp_path, body.encode())
    assert extraction._get_extractor(source) is extraction.extract_matlab
    assert not result["nodes"] and not result["edges"]


@pytest.mark.parametrize("failure", ["missing", "load-failed", "partial"])
def test_req_matlab001_ac01_native_fallback_provider_failure_is_inconclusive(tmp_path, monkeypatch, failure):
    """The optional classification proof never converts provider failure into native authority."""
    if failure == "missing":
        monkeypatch.setitem(sys.modules, "tree_sitter_objc", None)
    elif failure == "partial":
        monkeypatch.setitem(sys.modules, "tree_sitter_objc", SimpleNamespace())
    else:
        import tree_sitter_objc
        def fail():
            raise RuntimeError("public grammar provider failure")
        monkeypatch.setattr(tree_sitter_objc, "language", fail)
    body = b"int odd(int x) { return x % 2; } @interface Root\n- (int)read;\n@end\n"
    source, result = _facade(tmp_path, body)
    assert extraction._get_extractor(source) is extraction.extract_matlab
    assert result["failed_sources"] and not result["nodes"] and not result["edges"]


def test_req_matlab001_ac01_shared_suffix_admission_keeps_prefix_bound(tmp_path):
    """A declaration outside the owned prefix cannot be borrowed by classification."""
    body = b"int odd(int x) { return x % 2; }\n".ljust(256 * 1024, b" ")
    source, result = _facade(tmp_path, body + b"@interface Root\n- (int)read;\n@end\n")
    assert extraction._get_extractor(source) is extraction.extract_matlab
    assert not result["nodes"] and not result["edges"]


def test_req_matlab001_ac01_long_macro_payload_cannot_supply_native_markers(tmp_path):
    """A long continued macro stays inert while its following declaration remains visible."""
    body = b"#define DOC \\\n" + b"  @interface Ghost \\\n" * 6000 + b"0\n@interface Root\n- (int)read;\n@end\n"
    assert len(body) < 256 * 1024
    source, result = _facade(tmp_path, body)
    assert extraction._get_extractor(source) is extraction.extract_objc
    assert not result["failed_sources"]
    assert {"Root", "-read"} <= {node["label"] for node in result["nodes"]}
    assert "Ghost" not in {node["label"] for node in result["nodes"]}
