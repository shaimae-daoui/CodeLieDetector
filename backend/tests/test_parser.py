from hypothesis import given
from hypothesis import strategies as st

from backend.modules.parser import parse_code


def test_empty_input():
    assert parse_code("   ").status == "empty"


def test_syntax_error_reports_line():
    r = parse_code("x = 1\ndef f(:\n    pass\n")
    assert r.status == "syntax_error"
    assert r.error_line == 2


def test_imports_functions_classes():
    code = "import os.path\nfrom numpy import array\nclass A: pass\ndef f(): pass\n"
    r = parse_code(code)
    assert r.status == "ok"
    assert r.imports == ["numpy", "os"]
    assert r.functions == ["f"]
    assert r.classes == ["A"]


def test_relative_import_ignored():
    assert parse_code("from . import x").imports == []


@given(st.text())
def test_never_crashes(source):
    assert parse_code(source).status in {"ok", "empty", "syntax_error"}